#include "types.h"
#include "GameSettings.h"
#include "Overhead.h"
#include "SaveLoadGame.h"
#include "Game Clock.h"
#include "Game Events.h"
#include "LaptopSave.h"

#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <unistd.h>

extern BOOLEAN fShowTownFlag;

namespace {
enum class Injection { armed, consumed };

Injection injection = Injection::armed;
CHAR8* bufferStart;
INT32 bufferSize;
int attempt;
int destroyStep;
bool headerOk;
GAME_OPTIONS optionsBefore;
bool optionsSnapshot;
UINT32 eventCount;
// Fresh version-187 campaign without laptop attachments. Independently measured on the reader.
constexpr int profileBytes = 8089;
constexpr int profileCount = 255;
int profileStart;
int profilesRead;
constexpr int eventOffset = sizeof(SAVED_GAME_HEADER) + sizeof(GAME_OPTIONS) +
	sizeof(TacticalStatusType) + 2 * sizeof(INT16) + sizeof(INT8) + GAME_CLOCK_WIRE_BYTES;
static_assert(sizeof(UINT32) == 4 && sizeof(STRATEGICEVENT) == 32);

const char* failureMode()
{
	static const char* value = [] {
		const char* text = std::getenv("JA2_TEST_LATE_LOAD_FAILURE");
		return text ? text : "";
	}();
	return value;
}

bool readerMode() { return std::strcmp(failureMode(), "reader") == 0; }
bool clockMode() { return std::strcmp(failureMode(), "clock") == 0; }
bool teamMode() { return std::strcmp(failureMode(), "team") == 0; }
bool profileMode() { return std::strcmp(failureMode(), "profile") == 0; }
bool laptopMode() { return profileMode() || std::strcmp(failureMode(), "laptop") == 0; }
bool eventPrefixMode() { return laptopMode() || std::strcmp(failureMode(), "event") == 0; }

int output()
{
	static const int fd = [] {
		const char* text = std::getenv("JA2_TEST_LATE_LOAD_FD");
		if (!text || !*text) return -1;
		char* end = nullptr;
		const long value = std::strtol(text, &end, 10);
		return end && !*end && value >= 3 && value <= 0x7fffffff ? static_cast<int>(value) : -1;
	}();
	return fd;
}

void record(const char* kind, int current, int span, int size, int offset, int ok, int real)
{
	const int fd = output();
	if (fd < 0 || dprintf(fd, "%s %d %d %d %d %d %d\n",
	                     kind, current, span, size, offset, ok, real) < 0)
		std::abort();
}

void destroy(int expected)
{
	if (eventPrefixMode() && attempt == 1)
	{
		record("destroy", attempt, expected, 0, 0, 0, 1);
		std::abort();
	}
	if ((!readerMode() && !clockMode()) || injection != Injection::armed || attempt != 1) return;
	if (++destroyStep != expected || LastLoadAttemptPreservedCurrentState() != FALSE)
		std::abort();
	record("destroy", attempt, expected, 0, 0, 1, 1);
}
}

extern BOOLEAN gfBufferLoadFailed;
extern CHAR8* gpLoadBufferStart;
extern INT32 giLoadBufferSize;

extern "C" BOOLEAN __real__Z18LoadDataFromBufferPvRPciS0_iPKc(
	PTR, CHAR8*&, INT32, CHAR8*, INT32, const CHAR8*);
extern "C" BOOLEAN __real__Z18LoadDataFromBufferPvRPciPKc(
	PTR, CHAR8*&, INT32, const CHAR8*);
extern "C" BOOLEAN __real__Z20ValidateDataInBufferPcS_ii(CHAR8*, CHAR8*, INT32, INT32);

extern "C" BOOLEAN __wrap__Z20ValidateDataInBufferPcS_ii(
	CHAR8* source, CHAR8* start, INT32 span, INT32 size)
{
	const BOOLEAN accepted = __real__Z20ValidateDataInBufferPcS_ii(source, start, span, size);
	if (!readerMode() && !clockMode() && !teamMode() && !eventPrefixMode()) return accepted;
	// Incident records also validate their buffer, but only after teardown.
	// Their result is not the tactical preflight and must not be injected.
	if (!LastLoadAttemptPreservedCurrentState()) return accepted;
	const bool same = headerOk && start == bufferStart && span == bufferSize &&
		gpLoadBufferStart == bufferStart && giLoadBufferSize == bufferSize;
	const int offset = same && source >= start && source <= start + span
		? static_cast<int>(source - start) : -1;
	constexpr int sectorBytes = 2 * sizeof(INT16) + sizeof(INT8);
	const int bytes = static_cast<int>(sizeof(TacticalStatusType)) + sectorBytes +
		GAME_CLOCK_WIRE_BYTES;
	const bool valid = same && destroyStep == 0 &&
		LastLoadAttemptPreservedCurrentState() == TRUE &&
		optionsSnapshot && !std::memcmp(&gGameOptions, &optionsBefore, sizeof(optionsBefore)) &&
		offset == static_cast<int>(sizeof(SAVED_GAME_HEADER) + sizeof(GAME_OPTIONS)) && size == bytes &&
		bytes > static_cast<int>(sizeof(gTacticalStatus.uiFlags)) &&
		span - offset >= bytes && accepted == TRUE;
	BOOLEAN result = accepted;
	if (readerMode() && injection == Injection::armed && attempt == 1 && valid)
	{
		injection = Injection::consumed;
		result = FALSE;
	}
	record("tactical", attempt, span, bytes, offset, valid, result != FALSE);
	return result;
}

extern "C" BOOLEAN __wrap__Z18LoadDataFromBufferPvRPciPKc(
	PTR destination, CHAR8*& source, INT32 size, const CHAR8* label)
{
	if ((teamMode() || eventPrefixMode()) && injection == Injection::armed && attempt == 1 && label &&
		std::strcmp(label, "field by field data") == 0)
	{
		const bool same = headerOk && gpLoadBufferStart == bufferStart &&
			giLoadBufferSize == bufferSize;
		const int offset = same && source >= bufferStart && source <= bufferStart + bufferSize
			? static_cast<int>(source - bufferStart) : -1;
		const int teamOffset = static_cast<int>(sizeof(SAVED_GAME_HEADER) +
			sizeof(GAME_OPTIONS) + sizeof(gTacticalStatus.uiFlags));
		if (!same || size != static_cast<INT32>(sizeof(gTacticalStatus.Team)) ||
			offset != teamOffset)
			return __real__Z18LoadDataFromBufferPvRPciPKc(destination, source, size, label);
		bool valid = same && destroyStep == 0 &&
			LastLoadAttemptPreservedCurrentState() == TRUE && destination &&
			destination != &gTacticalStatus.Team &&
			size == static_cast<INT32>(sizeof(gTacticalStatus.Team)) &&
			offset == teamOffset && bufferSize - offset >= size &&
			gfBufferLoadFailed == FALSE;
		if (!valid) std::abort();
		if (eventPrefixMode())
		{
			constexpr int recordsOffset = eventOffset + sizeof(UINT32);
			if (bufferSize < recordsOffset) std::abort();
			std::memcpy(&eventCount, bufferStart + eventOffset, sizeof(eventCount));
			if (eventCount == 0 || eventCount > (bufferSize - recordsOffset) / sizeof(STRATEGICEVENT))
				std::abort();
			const BOOLEAN result = __real__Z18LoadDataFromBufferPvRPciPKc(destination, source, size, label);
			if (!result) std::abort();
			// End the private view one byte before the selected boundary.
			const int eventsEnd = recordsOffset + static_cast<int>(eventCount * sizeof(STRATEGICEVENT));
			constexpr int laptopHeader = sizeof(LaptopSaveInfoStruct);
			if (laptopMode() && bufferSize - eventsEnd < laptopHeader) std::abort();
			int end = eventsEnd + (laptopMode() ? laptopHeader : 0);
			if (profileMode())
			{
				const auto* laptop = bufferStart + eventsEnd;
				if (laptop[offsetof(LaptopSaveInfoStruct, usNumberOfBobbyRayOrderUsed)] ||
					laptop[offsetof(LaptopSaveInfoStruct, ubNumberLifeInsurancePayoutUsed)] ||
					bufferSize - end < profileCount * profileBytes) std::abort();
				profileStart = end;
				for (int i = 0; i < profileCount; ++i)
				{
					INT32 inventory;
					std::memcpy(&inventory, bufferStart + end + 924, sizeof(inventory));
					if (inventory != 55) std::abort();
					end += profileBytes;
				}
			}
			giLoadBufferSize = end - 1;
			injection = Injection::consumed;
			record(profileMode() ? "profile_cut" : laptopMode() ? "laptop_cut" : "event_cut", attempt, bufferSize,
				giLoadBufferSize, eventOffset, 1, eventCount);
			return result;
		}
		TacticalTeamType savedTeams[MAXTEAMS]{};
		std::memcpy(savedTeams, source, sizeof(savedTeams));
		const UINT32 maximum = gGameExternalOptions.ubGameMaximumNumberOfEnemies;
		const UINT32 first = savedTeams[ENEMY_TEAM].bFirstID.i;
		valid = maximum > 0 && maximum < UINT16_MAX &&
			first < TOTAL_SOLDIERS && first + maximum < TOTAL_SOLDIERS;
		if (!valid) std::abort();
		savedTeams[ENEMY_TEAM].bLastID.i = static_cast<UINT16>(first + maximum);
		std::memcpy(source, savedTeams, sizeof(savedTeams));
		const BOOLEAN result = __real__Z18LoadDataFromBufferPvRPciPKc(
			destination, source, size, label);
		auto* teams = static_cast<TacticalTeamType*>(destination);
		valid = result && teams[ENEMY_TEAM].bFirstID.i == first &&
			teams[ENEMY_TEAM].bLastID.i == first + maximum;
		if (!valid) std::abort();
		const UINT32 count = teams[ENEMY_TEAM].bLastID.i -
			teams[ENEMY_TEAM].bFirstID.i + 1;
		if (count != maximum + 1) std::abort();
		injection = Injection::consumed;
		record("team", attempt, bufferSize, size, offset, 1,
			static_cast<int>((maximum << 16) | count));
		return result;
	}
	if (eventPrefixMode() && attempt == 2 && label && std::strcmp(label, "uiNumGameEvents") == 0)
	{
		const bool valid = headerOk && gpLoadBufferStart == bufferStart && giLoadBufferSize == bufferSize &&
			source == bufferStart + eventOffset && size == sizeof(UINT32) && destination;
		const BOOLEAN result = __real__Z18LoadDataFromBufferPvRPciPKc(destination, source, size, label);
		const bool ok = valid && result && source == bufferStart + eventOffset + size &&
			*static_cast<UINT32*>(destination) == eventCount;
		record("event_read", attempt, bufferSize, size, eventOffset, ok, result != FALSE);
		return result;
	}
	if (laptopMode() && attempt == 2 && label && std::strcmp(label, "LaptopSaveInfo") == 0)
	{
		const int offset = eventOffset + sizeof(UINT32) + eventCount * sizeof(STRATEGICEVENT);
		const bool valid = headerOk && gpLoadBufferStart == bufferStart && giLoadBufferSize == bufferSize &&
			source == bufferStart + offset && size == sizeof(LaptopSaveInfoStruct) && destination;
		const BOOLEAN result = __real__Z18LoadDataFromBufferPvRPciPKc(destination, source, size, label);
		const bool ok = valid && result && source == bufferStart + offset + size;
		record("laptop_read", attempt, bufferSize, size, offset, ok, result != FALSE);
		return result;
	}
	if (profileMode() && label && std::strcmp(label, "MERCPROFILESTRUCT::bGrowthModifierExpLevel") == 0)
	{
		if (attempt != 2 || !headerOk || gpLoadBufferStart != bufferStart || giLoadBufferSize != bufferSize ||
			!destination || size != 1 || gfBufferLoadFailed || profilesRead >= profileCount ||
			bufferSize - profileStart < profileCount * profileBytes ||
			source != bufferStart + profileStart + (profilesRead + 1) * profileBytes - 1) std::abort();
		const BOOLEAN result = __real__Z18LoadDataFromBufferPvRPciPKc(destination, source, size, label);
		if (!result || gfBufferLoadFailed || source != bufferStart + profileStart + (profilesRead + 1) * profileBytes)
			std::abort();
		if (++profilesRead == profileCount)
			record("profile_read", attempt, bufferSize, profilesRead, profileStart, 1, 1);
		return result;
	}
	if (!clockMode() || injection != Injection::armed || attempt != 1 ||
		!label || std::strcmp(label, "TimeCompressMode") != 0)
		return __real__Z18LoadDataFromBufferPvRPciPKc(destination, source, size, label);
	const bool same = headerOk && gpLoadBufferStart == bufferStart &&
		giLoadBufferSize == bufferSize;
	const int offset = same && source >= bufferStart && source <= bufferStart + bufferSize
		? static_cast<int>(source - bufferStart) : -1;
	constexpr int sectorBytes = 2 * sizeof(INT16) + sizeof(INT8);
	const int clockOffset = static_cast<int>(sizeof(SAVED_GAME_HEADER) + sizeof(GAME_OPTIONS) +
		sizeof(TacticalStatusType)) + sectorBytes;
	const bool valid = same && destroyStep == 12 &&
		LastLoadAttemptPreservedCurrentState() == FALSE && destination &&
		size == static_cast<INT32>(sizeof(INT32)) && offset == clockOffset &&
		bufferSize - offset >= GAME_CLOCK_WIRE_BYTES && gfBufferLoadFailed == FALSE;
	if (!valid) std::abort();
	injection = Injection::consumed;
	const INT32 originalSize = giLoadBufferSize;
	giLoadBufferSize = offset + size - 1;
	const BOOLEAN result = __real__Z18LoadDataFromBufferPvRPciPKc(
		destination, source, size, label);
	giLoadBufferSize = originalSize;
	const bool failed = result == FALSE && gfBufferLoadFailed == TRUE && source == bufferStart + offset;
	record("clock", attempt, bufferSize, size, offset, valid && failed, result != FALSE);
	return result;
}

extern "C" BOOLEAN __wrap__Z18LoadDataFromBufferPvRPciS0_iPKc(
	PTR destination, CHAR8*& source, INT32 size, CHAR8* start, INT32 span, const CHAR8* label)
{
	const bool header = label && std::strcmp(label, "SaveGameHeader") == 0;
	const bool options = label && std::strcmp(label, "gGameOptions") == 0;
	if (header)
	{
		++attempt;
		std::memcpy(&optionsBefore, &gGameOptions, sizeof(optionsBefore));
		optionsSnapshot = true;
		CHAR8* const before = source;
		const BOOLEAN result = __real__Z18LoadDataFromBufferPvRPciS0_iPKc(
			destination, source, size, start, span, label);
		headerOk = result && destination && before == start && size == static_cast<INT32>(sizeof(SAVED_GAME_HEADER)) &&
			span >= size && source == before + size && !std::memcmp(destination, before, static_cast<std::size_t>(size));
		if (profileMode() && (!headerOk || static_cast<SAVED_GAME_HEADER*>(destination)->uiSavedGameVersion != 187))
			std::abort();
		bufferStart = start;
		bufferSize = span;
		record("header", attempt, span, size, before == start ? 0 : -1, headerOk, 1);
		return result;
	}
	if (options)
	{
		const bool same = headerOk && start == bufferStart && span == bufferSize;
		const int offset = same && source >= start && source <= start + span
			? static_cast<int>(source - start) : -1;
		const bool valid = same && optionsSnapshot && destination && destination != &gGameOptions &&
			size == static_cast<INT32>(sizeof(GAME_OPTIONS)) &&
			offset == static_cast<int>(sizeof(SAVED_GAME_HEADER)) &&
			!std::memcmp(&gGameOptions, &optionsBefore, sizeof(optionsBefore));
		const BOOLEAN result = __real__Z18LoadDataFromBufferPvRPciS0_iPKc(
			destination, source, size, start, span, label);
		record("options", attempt, span, size, offset, valid && result, 1);
		if (!readerMode() && !clockMode() && !teamMode() && !eventPrefixMode() &&
			injection == Injection::armed && valid && result)
		{
			injection = Injection::consumed;
			GAME_OPTIONS& candidate = *static_cast<GAME_OPTIONS*>(destination);
			candidate.ubInventorySystem = INVENTORY_OLD;
			candidate.ubAttachmentSystem = ATTACHMENT_NEW;
			candidate.ubSquadSize = 6;
			record("candidate", attempt, candidate.ubInventorySystem,
			       candidate.ubAttachmentSystem, candidate.ubSquadSize, 1, 1);
		}
		return result;
	}
	return __real__Z18LoadDataFromBufferPvRPciS0_iPKc(destination, source, size, start, span, label);
}

void RecordLateLoadResult(BOOLEAN result)
{
	if (!teamMode() && !eventPrefixMode()) return;
	const LOAD_SAVED_GAME_ATTEMPT state = LastLoadAttemptState();
	const bool expected = attempt == 1
		? result == FALSE && state.fPreservedCurrentState == TRUE && state.uiPreflightResult == (teamMode() ? 6u : 0u)
		: attempt == 2 && result == TRUE && state.fPreservedCurrentState == FALSE &&
			state.uiPreflightResult == 0;
	const char* kind = teamMode() ? "team_result" : profileMode() ? "profile_result" :
		laptopMode() ? "laptop_result" : "event_result";
	record(kind, attempt, static_cast<int>(state.uiPreflightResult),
		state.fPreservedCurrentState, destroyStep,
		injection == Injection::consumed && expected, result != FALSE);
}

extern "C" void __real__Z16TrashAllSoldiersv();
extern "C" void __wrap__Z16TrashAllSoldiersv()
{
	destroy(1);
	__real__Z16TrashAllSoldiersv();
}

extern "C" void __real__Z18EmptyDialogueQueuev();
extern "C" void __wrap__Z18EmptyDialogueQueuev()
{
	destroy(destroyStep == 1 ? 2 : 12);
	__real__Z18EmptyDialogueQueuev();
}

extern "C" void __real__Z29StopAnyCurrentlyTalkingSpeechv();
extern "C" void __wrap__Z29StopAnyCurrentlyTalkingSpeechv()
{
	destroy(3);
	__real__Z29StopAnyCurrentlyTalkingSpeechv();
}

extern "C" void __real__Z21ZeroAnimSurfaceCountsv();
extern "C" void __wrap__Z21ZeroAnimSurfaceCountsv()
{
	destroy(4);
	__real__Z21ZeroAnimSurfaceCountsv();
}

extern "C" void __real__Z17ShutdownNPCQuotesv();
extern "C" void __wrap__Z17ShutdownNPCQuotesv()
{
	destroy(5);
	__real__Z17ShutdownNPCQuotesv();
}

extern "C" void __real__Z18SetFastForwardModeh(BOOLEAN);
extern "C" void __wrap__Z18SetFastForwardModeh(BOOLEAN enabled)
{
	destroy(6);
	__real__Z18SetFastForwardModeh(enabled);
}

extern "C" void __real__Z20SetClockSpeedPercentf(FLOAT);
extern "C" void __wrap__Z20SetClockSpeedPercentf(FLOAT percent)
{
	destroy(7);
	__real__Z20SetClockSpeedPercentf(percent);
}

extern "C" void __real__Z10TrashWorldv();
extern "C" void __wrap__Z10TrashWorldv()
{
	destroy(8);
	__real__Z10TrashWorldv();
}

extern "C" void __real__Z22ShutdownStrategicLayerv();
extern "C" void __wrap__Z22ShutdownStrategicLayerv()
{
	destroy(9);
	__real__Z22ShutdownStrategicLayerv();
}

extern "C" void __real__Z21FreeGlobalMessageListv();
extern "C" void __wrap__Z21FreeGlobalMessageListv()
{
	destroy(10);
	__real__Z21FreeGlobalMessageListv();
}

extern "C" BOOLEAN __real__Z16InitTacticalSaveh(BOOLEAN);
extern "C" BOOLEAN __wrap__Z16InitTacticalSaveh(BOOLEAN create)
{
	destroy(11);
	return __real__Z16InitTacticalSaveh(create);
}

extern "C" void __real__Z19ToggleShowTownsModev();

extern "C" void __wrap__Z19ToggleShowTownsModev()
{
	const int before = fShowTownFlag;
	__real__Z19ToggleShowTownsModev();
	record("town", 0, 0, 0, before, fShowTownFlag, 1);
}
