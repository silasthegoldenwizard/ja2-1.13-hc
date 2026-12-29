#include "types.h"
#ifdef JA2_TEST_POOL_INSERT
#include "Overhead.h"
#include "Handle Items.h"
// Count cross-unit callers (map placement and pool refresh) independently
// of the Rust export and its callback. Local drops do not cross this link.
extern "C" {
void count_ja2_save_pool_insert_add(void*);
void count_ja2_save_pool_insert_indexed(void*);
decltype(AddItemToPool) __real__Z13AddItemToPooliP10OBJECTTYPEahtas;
decltype(AddItemToPoolAndGetIndex) __real__Z24AddItemToPoolAndGetIndexiP10OBJECTTYPEahta9SoldierIDPi;
OBJECTTYPE* __wrap__Z13AddItemToPooliP10OBJECTTYPEahtas(
    INT32 grid, OBJECTTYPE* obj, INT8 visible, UINT8 level, UINT16 flags, INT8 height, INT16 soldier) {
    count_ja2_save_pool_insert_add(__builtin_extract_return_addr(__builtin_return_address(0)));
    return __real__Z13AddItemToPooliP10OBJECTTYPEahtas(grid, obj, visible, level, flags, height, soldier);
}
OBJECTTYPE* __wrap__Z24AddItemToPoolAndGetIndexiP10OBJECTTYPEahta9SoldierIDPi(
    INT32 grid, OBJECTTYPE* obj, INT8 visible, UINT8 level, UINT16 flags, INT8 height, SoldierID soldier, INT32* index) {
    count_ja2_save_pool_insert_indexed(__builtin_extract_return_addr(__builtin_return_address(0)));
    return __real__Z24AddItemToPoolAndGetIndexiP10OBJECTTYPEahta9SoldierIDPi(
        grid, obj, visible, level, flags, height, soldier, index);
}
}
#endif
#ifdef JA2_TEST_RUST_CALLS
#include "FileManIO.h"
#endif
#include "native_input.h"
#include "screenids.h"
#include "HelpScreen.h"
#include "Fade Screen.h"
#include "JA2 Splash.h"
#include "email.h"
#include "mousesystem.h"
#include "native_buttons.h"
#ifdef JA2_TEST_FADE
#include "fade_probe.h"
#include "loading_probe.h"
#include "playlist_probe.h"
#include "progress_probe.h"
#include "menu_probe.h"
#include "widget_probe.h"
#include "intro_probe.h"
#include "smk_picture.h"
#include "splash_probe.h"
#endif
#ifdef JA2_TEST_XML_POST
#include "xml_post_probe.h"
#endif
#ifdef JA2_TEST_FLOWER_GALLERY
#include "Button System.h"
#include "laptop.h"
#include "LaptopSave.h"
extern INT16 iScreenWidthOffset, iScreenHeightOffset;
extern INT32 gLaptopButton[7];
extern BOOLEAN fMaximizingProgram, gfRedrawFloristGallery;
extern MOUSE_REGION gBookmarkMouseRegions[MAX_BOOKMARKS];
extern UINT8 gubCurFlowerIndex, gubCurNumberOfFlowers, gubPrevNumberOfFlowers;
extern UINT32 guiGalleryButton[3], guiFloralGalleryButton[2], guiFlowerImages[3];
#endif
#ifdef JA2_TEST_IMP_PAGE
#ifdef JA2_TEST_RUST_CALLS
#include "imp_calls.h"
#endif
#include "Button System.h"
#include "laptop.h"
#include "LaptopSave.h"
#include "CharProfile.h"
extern INT32 gLaptopButton[7], giIMPMainPageButton[6], iPreviousImpPage, iStringPos;
extern BOOLEAN fMaximizingProgram;
extern MOUSE_REGION gBookmarkMouseRegions[MAX_BOOKMARKS];
#endif
#ifdef JA2_TEST_LEDGER
#include "Button System.h"
#include "history.h"
#include "finances.h"
#include "files.h"
#include "laptop.h"
#include "LaptopSave.h"
#include "aim.h"
#include "Soldier Profile.h"
#include "Soldier Control.h"
#include "GameSettings.h"
#include "Strategic Status.h"
#include "Game Clock.h"
#include "Game Events.h"
extern INT16 gWorldSectorX, gWorldSectorY;
extern INT8 gbWorldSectorZ;
extern BOOLEAN gfWorldLoaded;
extern UINT32 guiGameSecondsPerRealSecond;
#include "Assignments.h"
#include "Strategic Movement.h"
#include "Squads.h"
#include "Handle UI.h"
extern BOOLEAN gfHandleHeli, gfTacticalDoHeliRun;
#include "Overhead.h"
extern UINT32 uniqueIDMask[8];
#include "Map Screen Interface.h"
extern INT16 bSelectedInfoChar;
extern BOOLEAN fSelectedListOfMercsForMapScreen[CODE_MAXIMUM_NUMBER_OF_PLAYER_SLOTS];
extern MOUSE_REGION gTeamListNameRegion[], gTeamListAssignmentRegion[];
#include "mapscreen.h"
#include "vobject.h"
extern UILayout_CharList UI_CHARLIST;
extern UINT32 guiSAVEBUFFER;
#include "message.h"
#include "Render Dirty.h"
extern UINT16 SCREEN_HEIGHT;
extern VIDEO_OVERLAY gVideoOverlays[];
extern UINT32 guiNumVideoOverlays;
extern void BlitString(VIDEO_OVERLAY*);
#include "vsurface.h"
#include <language.hpp>
extern UINT8 gubStartOfMapScreenMessageList, gubEndOfMapScreenMessageList, gubFirstMapscreenMessageIndex;
extern UINT32 guiSliderBar, guiMapMessageScrollButtons[2];
extern INT16 gTacticalMsgFilterPriority;
extern UINT16 MESSAGE_SCROLL_AREA_START_X;
extern MOUSE_REGION gMapMessageScrollBarRegion;
extern MOUSE_REGION gMapPauseRegion;
#include <algorithm>
extern UINT8 gubCurrentSortMode, gubOldSortMode, gubCurrentListMode, gubOldListMode;
extern UINT8 START_MERC, gbCurrentIndex, gbCurrentSoldier, gbCurrentSoldierBio;
extern INT32 PAGE_BUTTON, giNextButton, giPreviousButton;
extern INT32 giAuthorizeButton[2], giContractLengthButton[3];
extern INT32 giContractAmount;
extern UINT32 guiPopUpOkButton;
extern UINT8 gubPopUpBoxAction;
extern INT32 giIdOfLastHiredMerc;
static bool arrivalPending;
extern BOOLEAN gfBuyEquipment;
extern UINT8 gubContractLength;
extern UINT8 gubVideoConferencingMode, gubVideoConferencingPreviousMode;
extern BOOLEAN gfFirstTimeInContactScreen;
extern MOUSE_REGION gMercFaceMouseRegions[NUM_PROFILES];
extern MOUSE_REGION gSelectedPriceBoxRegion, gSelectedAscendBoxRegion, gSelectedNameBoxRegion, gSelectedDescendBoxRegion;
extern MOUSE_REGION gBookmarkMouseRegions[MAX_BOOKMARKS];
extern INT32 gLaptopMinButton[1], gLaptopProgramStates[6];
extern BOOLEAN fMaximizingProgram, fMinizingProgram;
extern INT32 iHighLightFileLine, giFilesPage;
extern UINT32 giFilesPageButtons[];
extern BOOLEAN fWaitAFrame;
extern BOOLEAN fInFilesMode;
extern MOUSE_REGION pFilesRegions[];
extern INT32 gLaptopButton[7], giFinanceButton[4], iCurrentPage, iCurrentHistoryPage;
extern BOOLEAN fInHistoryMode, fInFinancialMode;
#endif
#ifdef JA2_TEST_WORLD_CLOCK
#include "Game Clock.h"
extern BOOLEAN fClockMouseRegionCreated, gfIgnoreScrolling, gfPauseClock;
extern INT32 iPausedPopUpBox;
extern UINT16 usPausedActualWidth, usPausedActualHeight;
#include "Timer Control.h"
#endif

#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <pthread.h>
#include <sys/resource.h>
#include <time.h>

namespace sgp { class SDLPresentation; }
extern UINT32 guiCurrentScreen;
extern BOOLEAN gfMainMenuScreenEntry, fInitialRender, gfGIOScreenEntry;
extern BOOLEAN gfEnterLapTop, fCurrentlyInLaptop, fExitingLaptopFlag;
extern BOOLEAN fInMapMode, gfFirstMapscreenFrame, fShowTownFlag, fShowMineFlag, fShowTeamFlag;
extern BOOLEAN fShowItemsFlag, fShowMilitia;
extern UINT8 gusMapDisplayColourMode;
extern INT16 gsHighlightSectorX, gsHighlightSectorY;
extern INT32 giSortStateForMapScreenList;
extern BOOLEAN giSortOrderAscending;
extern BOOLEAN gfFadeInitialized, gfFadeIn, gfFadeInDone;
extern BOOLEAN gfSaveGame, gfSaveLoadScreenEntry;
extern UINT16 PAGE_SLOT, VAL_SLOT_START;
extern INT32 gbSelectedSaveLocation;
extern MOUSE_REGION gNewMailIconRegion;
extern INT32 giMessageId;
extern INT32 giMessageButton[];
extern INT32 giSortButton[];
extern INT32 giDeleteMailButton[], iDeleteId;
extern MOUSE_REGION pEmailRegions[];
extern INT32 iViewerPositionY, iTotalHeight;
extern BOOLEAN fSortSubjectUpwards;
extern BOOLEAN fOldDisplayMessageFlag;
void DoneFadeInForSaveLoadScreen();

#ifdef JA2_TEST_LEDGER
#include "aim_input.h"

static bool trackingMessages;
static HVOBJECT messageSlider;
static int displayedMessage = -1, sliderOffset = -1;

extern "C" BOOLEAN __real__Z14GetVideoObjectPP12TAG_HVOBJECTj(HVOBJECT*, UINT32);
extern "C" BOOLEAN __wrap__Z14GetVideoObjectPP12TAG_HVOBJECTj(HVOBJECT* out, UINT32 id)
{
    const BOOLEAN ok = __real__Z14GetVideoObjectPP12TAG_HVOBJECTj(out, id);
    if (trackingMessages && id == guiSliderBar) {
        if (!ok || !out || !*out) std::abort();
        messageSlider = *out;
    }
    return ok;
}

static bool observeArrows, drawingArrows;
static unsigned arrowMask, arrowCount, arrowErrors;
static int arrowY[3];

extern "C" BOOLEAN __real__Z14BltVideoObjectjP12TAG_HVOBJECTtiijP6blt_fx(UINT32, HVOBJECT, UINT16, INT32, INT32, UINT32, blt_fx*);
extern "C" BOOLEAN __wrap__Z14BltVideoObjectjP12TAG_HVOBJECTtiijP6blt_fx(
    UINT32 surface, HVOBJECT object, UINT16 frame, INT32 x, INT32 y, UINT32 flags, blt_fx* fx)
{
    const BOOLEAN ok = __real__Z14BltVideoObjectjP12TAG_HVOBJECTtiijP6blt_fx(surface, object, frame, x, y, flags, fx);
    if (messageSlider && object == messageSlider) {
        if (!ok || frame != 8 || surface != FRAME_BUFFER || x != MESSAGE_SCROLL_AREA_START_X + 2 ||
            flags != VO_BLT_SRCTRANSPARENCY || fx) std::abort();
        messageSlider = nullptr;
        displayedMessage = gubFirstMapscreenMessageIndex;
        sliderOffset = y - gMapMessageScrollBarRegion.RegionTopLeftY;
    }
    if (drawingArrows) {
        if (!ok || !object || frame || x != UI_CHARLIST.Region.x + 1 || surface != guiSAVEBUFFER ||
            flags != VO_BLT_SRCTRANSPARENCY || fx || arrowCount >= 3)
            ++arrowErrors;
        else
            arrowY[arrowCount++] = y;
    }
    return ok;
}

extern "C" void __real__Z33HandleDisplayOfSelectedMercArrowsv();
extern "C" void __wrap__Z33HandleDisplayOfSelectedMercArrowsv()
{
    const int row = bSelectedInfoChar;
    drawingArrows = observeArrows && (row == 0 || row == 1);
    arrowCount = 0;
    __real__Z33HandleDisplayOfSelectedMercArrowsv();
    if (!drawingArrows) return;
    drawingArrows = false;
    const bool a = fSelectedListOfMercsForMapScreen[0] == TRUE;
    const bool b = fSelectedListOfMercsForMapScreen[1] == TRUE;
    const int y0 = gTeamListNameRegion[0].RegionTopLeftY - 1;
    const int y1 = gTeamListNameRegion[1].RegionTopLeftY - 1;
    if (FIRSTmercTOdisplay || y0 >= y1 || arrowCount != 1u + a + b || arrowY[0] != (row ? y1 : y0) ||
        (a && arrowY[1] != y0) || (b && arrowY[1+a] != y1))
        ++arrowErrors;
    else
        arrowMask |= 1u << (4*row + 2*b + a);
}
#endif

#ifdef JA2_TEST_LATE_LOAD_FAILURE
void RecordLateLoadResult(BOOLEAN result);
#endif

namespace {
using Ns = unsigned long long;
std::FILE* events;
pthread_t owner;
std::atomic_bool wrongThread{};
bool measure;
#ifdef JA2_TEST_MAIL
constexpr bool mail = true;
#else
constexpr bool mail = false;
#endif
bool inbox, opened, closed, panelProbe, panelSeen, panelHidden;
unsigned laptopVisits;
unsigned subjectClicks;
int expectedMailOrder = 12345;
unsigned letterWords, letterHash = 2166136261u;
bool subjectRequested;
unsigned presented, failures, loops, loaded, faded, completed;
enum class Screen { other, menu, options, laptop, map, load };
Screen drawn;
bool helpBefore, readyBefore;
bool laptopEscape;
bool inLoadFade;
unsigned unlocks, unpauses;
#ifdef JA2_TEST_LATE_LOAD_FAILURE
bool lateLoadFailed, lateDialogSeen, lateResumed, lateMenuSeen;
#endif

Ns now(clockid_t clock)
{
    timespec t{};
    if (clock_gettime(clock, &t)) std::abort();
    return Ns(t.tv_sec) * 1000000000 + t.tv_nsec;
}

void event(const char* label, Ns when = 0, int slot = -1, int rc = -1)
{
    rusage usage{};
    Ns cpu = 0;
    if (measure) {
        if (!when) when = now(CLOCK_MONOTONIC);
        cpu = now(CLOCK_PROCESS_CPUTIME_ID);
        if (getrusage(RUSAGE_SELF, &usage)) std::abort();
    }
    std::fprintf(events, "%s %llu %llu %ld %u %u %u %u %u %u %u %u %d %d",
                 label, when, cpu, usage.ru_maxrss, loops, presented, failures,
                 guiCurrentScreen, unsigned(fShowTownFlag), unsigned(fShowMineFlag),
                 unsigned(fShowTeamFlag), unsigned(gHelpScreen.uiFlags & 1), slot, rc);
    std::fprintf(events, " %u %u %u", unsigned(fShowMilitia), unsigned(fShowItemsFlag),
                 unsigned(gusMapDisplayColourMode));
    if (mail) {
        unsigned ids = 0, read = 0, fresh = 0;
        if (!std::strcmp(label, "save_before") || !std::strcmp(label, "save_return") ||
            !std::strcmp(label, "load_before") || !std::strcmp(label, "load_return") ||
            !std::strcmp(label, "post_load") || !std::strcmp(label, "mail_open") ||
            !std::strcmp(label, "inbox") || !std::strcmp(label, "mail_click") ||
            !std::strcmp(label, "mail_cancelled") || !std::strcmp(label, "mail_removed") ||
            !std::strcmp(label, "mail_closed") || !std::strcmp(label, "map_ready")) {
            if (!std::strcmp(label, "load_return")) expectedMailOrder = 12345;
            int place = 10000;
            for (auto item = pEmailList; item; item = item->Next) {
                if (!place || item->iId != (expectedMailOrder / place) % 10 - 1 ||
                    item->fRead > TRUE || item->fNew > TRUE)
                    std::abort();
                place /= 10;
                const unsigned bit = 1u << item->iId;
                ids |= bit;
                if (item->fRead) read |= bit;
                if (item->fNew) fresh |= bit;
            }
        }
        std::fprintf(events, " %u %u %u", ids, read, fresh);
    }
    std::fputc('\n', events);
    if (std::fflush(events)) std::abort();
}

#ifdef JA2_TEST_FLOWER_GALLERY
void flowerVisit(Ns time)
{
    enum class Phase { Browser, Link, Open, Gallery, Done };
    struct Point { int x, y; };
    static Phase phase = Phase::Browser;
    static int bookmark = -1;
    static int page = 0;
    static bool seen = false;
    static Point origin{};
    constexpr int starts[] = {0, 3, 6, 9, 6};
    constexpr int counts[] = {3, 3, 3, 1, 3};

    if (phase == Phase::Done || fLoadPendingFlag || fMaximizingProgram) return;

    const auto buttonAt = [](auto id) -> const GUI_BUTTON* {
        const auto i = static_cast<std::size_t>(id);
        return i < ButtonList.size() ? ButtonList[i] : nullptr;
    };
    const auto center = [](const auto& area) -> Point {
        const int left = area.RegionTopLeftX, right = area.RegionBottomRightX;
        const int top = area.RegionTopLeftY, bottom = area.RegionBottomRightY;
        const auto x = (left + right) / 2, y = (top + bottom) / 2;
        if (left > right || top > bottom || x < 0 || x >= 1280 || y < 0 || y >= 720)
            std::abort();
        return {x, y};
    };

    if (phase == Phase::Browser) {
        if (bookmark == -1) {
            for (int i = 0; i < MAX_BOOKMARKS; ++i) {
                const auto entry = LaptopSaveInfo.iBookMarkList[i];
                if (entry == -1) {
                    if (bookmark == -1) bookmark = i;
                } else if (bookmark != -1 || entry == FLORIST_BOOKMARK) {
                    std::abort();
                }
            }
            if (bookmark < 0 || bookmark >= MAX_BOOKMARKS - 1) std::abort();
            SetBookMark(FLORIST_BOOKMARK);
            if (LaptopSaveInfo.iBookMarkList[bookmark] != FLORIST_BOOKMARK ||
                LaptopSaveInfo.iBookMarkList[bookmark + 1] != -1)
                std::abort();
        }
        const auto* b = buttonAt(gLaptopButton[1]);
        if (!b || !(b->uiFlags & BUTTON_ENABLED)) return;
        const auto p = center(b->Area);
        event("flower_browser", time, p.x, p.y);
        phase = Phase::Link;
        return;
    }

    if (phase == Phase::Link) {
        if (!gfShowBookmarks) return;
        if (bookmark < 0 || bookmark >= MAX_BOOKMARKS ||
            LaptopSaveInfo.iBookMarkList[bookmark] != FLORIST_BOOKMARK)
            std::abort();
        const auto& region = gBookmarkMouseRegions[bookmark];
        if (!(region.uiFlags & MSYS_REGION_ENABLED)) return;
        const auto p = center(region);
        event("flower_link", time, p.x, p.y);
        phase = Phase::Open;
        return;
    }

    if (phase == Phase::Open) {
        if (gfShowBookmarks || guiCurrentLaptopMode != LAPTOP_MODE_FLORIST) return;
        for (const auto* b : ButtonList) {
            if (!b || b->XLoc != LAPTOP_SCREEN_UL_X + 210 ||
                b->YLoc != LAPTOP_SCREEN_WEB_UL_Y + 360 ||
                !(b->uiFlags & BUTTON_ENABLED))
                continue;
            const auto p = center(b->Area);
            event("flower_open", time, p.x, p.y);
            phase = Phase::Gallery;
            return;
        }
        return;
    }

    if (gfShowBookmarks || guiCurrentLaptopMode != LAPTOP_MODE_FLORIST_FLOWER_GALLERY ||
        gfRedrawFloristGallery || gubCurFlowerIndex != starts[page])
        return;

    if (!seen) {
        seen = true;
        return;
    }
    seen = false;
    const int count = counts[page];
    if (gubCurNumberOfFlowers != count || gubPrevNumberOfFlowers != count)
        std::abort();

    Point images[3]{};
    for (int i = 0; i < count; ++i) {
        const UINT32 id = guiGalleryButton[i];
        for (int j = 0; j < i; ++j)
            if (id == guiGalleryButton[j]) std::abort();

        const auto* b = buttonAt(id);
        if (!b || b->iIconID < 0 || static_cast<UINT32>(b->iIconID) != guiFlowerImages[i] ||
            b->usIconIndex != 0 || b->bIconXOffset != 5 || b->bIconYOffset != 5 ||
            b->fShiftImage != TRUE || (b->uiFlags & BUTTON_GENERIC))
            std::abort();

        const auto x = static_cast<int>(b->XLoc) + 5;
        const auto y = static_cast<int>(b->YLoc) + 5;
        if (x < 0 || x > 1280 - 60 || y < 0 || y > 720 - 70) std::abort();
        images[i] = {x, y};
        if (page == 0 && i == 0) origin = images[i];
        if (x != origin.x || y != origin.y + 112 * i) std::abort();
    }

    Point turn{};
    if (page < 4) {
        const auto* b = buttonAt(guiFloralGalleryButton[page == 3 ? 0 : 1]);
        if (!b || !(b->uiFlags & BUTTON_ENABLED)) std::abort();
        turn = center(b->Area);
    }

    event("flower_page", time, starts[page], count);
    for (int i = 0; i < count; ++i)
        event("flower_image", time, images[i].x, images[i].y);
    if (page < 4) event("flower_turn", time, turn.x, turn.y);
    if (++page == 5) phase = Phase::Done;
}
#endif

#ifdef JA2_TEST_IMP_PAGE
enum class ImpView { Inbox, Links, Welcome, Entry, Loading, Captions, Complete };
ImpView impView = ImpView::Inbox;
unsigned impMask, impLines;
int impChars;

extern "C" UINT32 __real__ZN3sgp18DrawNativeFontTextEiiPKwb(INT32, INT32, const CHAR16*, bool);
extern "C" UINT32 __wrap__ZN3sgp18DrawNativeFontTextEiiPKwb(
    INT32 x, INT32 y, const CHAR16* text, bool multi)
{
#ifdef JA2_TEST_RUST_CALLS
    auto measured = imp_calls::line;
    imp_calls::line.phase = imp_calls::Line::Phase::Empty;
#endif
    const auto rc = __real__ZN3sgp18DrawNativeFontTextEiiPKwb(x, y, text, multi);
    if (rc || !text || !*text || multi || !pthread_equal(pthread_self(), owner) ||
        impView != ImpView::Loading || guiCurrentLaptopMode != LAPTOP_MODE_CHAR_PROFILE ||
        iCurrentImpPage != IMP_MAIN_PAGE) return rc;
    for (unsigned i = 0; i < 4; ++i) {
        const auto id = giIMPMainPageButton[i + 2];
        if (id < 0 || static_cast<std::size_t>(id) >= ButtonList.size()) continue;
        const auto* b = ButtonList[id];
        if (!b || b->sWrappedWidth != 95 || !b->string || b->bTextXOffset != 10 ||
            b->bTextYOffset != 40 || y != b->YLoc + 40 || x < b->XLoc || x > b->XLoc + 105 ||
            std::wcscmp(b->string, text) != 0) continue;
#ifdef JA2_TEST_RUST_CALLS
        if (!measured.take(text, x - b->XLoc - 10)) {
            event("imp_line_mismatch", 0, static_cast<int>(i));
            impView = ImpView::Complete;
            return rc;
        }
#endif
        impMask |= 1u << i;
        ++impLines;
    }
    return rc;
}

void impVisit(Ns time)
{
    if (impView == ImpView::Complete || fMaximizingProgram || fLoadPendingFlag) return;
    if (impView == ImpView::Inbox) {
        const auto id = gLaptopButton[1];
        if (id < 0 || static_cast<std::size_t>(id) >= ButtonList.size() || !ButtonList[id]) return;
        const auto& area = ButtonList[id]->Area;
        event("imp_browser", time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
              (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
        impView = ImpView::Links;
    } else if (impView == ImpView::Links && gfShowBookmarks) {
        for (int i = 0; i < MAX_BOOKMARKS; ++i) {
            if (LaptopSaveInfo.iBookMarkList[i] != IMP_BOOKMARK) continue;
            const auto& area = gBookmarkMouseRegions[i];
            if (!(area.uiFlags & MSYS_REGION_ENABLED)) return;
            event("imp_link", time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                  (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
            impView = ImpView::Welcome;
            return;
        }
        event("imp_bookmark_missing", time);
        impView = ImpView::Complete;
    } else if (guiCurrentLaptopMode == LAPTOP_MODE_CHAR_PROFILE && !gfShowBookmarks &&
               iCurrentImpPage == iPreviousImpPage && !fButtonPendingFlag) {
        if (impView == ImpView::Welcome && iCurrentImpPage == IMP_HOME_PAGE) {
            event("imp_home", time, iStringPos, LaptopSaveInfo.fVisitedBookmarkAlready[IMP_BOOKMARK]);
            impView = ImpView::Entry;
        } else if (impView == ImpView::Entry && iCurrentImpPage == IMP_HOME_PAGE && iStringPos != impChars) {
            impChars = iStringPos;
            event("imp_typed", time, impChars);
            if (impChars == 6) impView = ImpView::Loading;
        } else if (impView == ImpView::Loading && iCurrentImpPage == IMP_MAIN_PAGE && impMask == 15) {
            impView = ImpView::Captions;
        } else if (impView == ImpView::Captions && iCurrentImpPage == IMP_MAIN_PAGE) {
            event("imp_ready", time, static_cast<int>(impMask), static_cast<int>(impLines));
            for (int i = 2; i < 6; ++i) {
                const auto id = giIMPMainPageButton[i];
                if (id < 0 || static_cast<std::size_t>(id) >= ButtonList.size() || !ButtonList[id]) std::abort();
                const auto* b = ButtonList[id];
                event("imp_label", time, b->XLoc + 10, b->YLoc + 40);
            }
            impView = ImpView::Complete;
        }
    }
}
#endif

struct Sample {
    static constexpr unsigned warmup = 32, count = 513;
    unsigned seen{};
    Ns times[count]{};

    void add(const char* start, const char* end, Ns time)
    {
        if (seen >= warmup + count || ++seen <= warmup) return;
        const auto i = seen - warmup - 1;
        if (measure) times[i] = time;
        if (!i) event(start, time);
        if (i == count - 1) event(end, time);
    }
};
Sample menu, map;

#ifdef JA2_TEST_LEDGER
UINT8 rosterExpected[NUM_PROFILES];
unsigned rosterCount;

void rosterResult(Ns time, bool name)
{
    auto& expected = rosterExpected;
    const unsigned count = MAX_NUMBER_MERCS;
    if (count != rosterCount || count < 2 || !std::equal(expected + count, expected + NUM_PROFILES, AimMercArray + count) ||
        std::find(expected, expected + count, 255) != expected + count) {
        event("roster_invalid", time, count);
        return;
    }
    if (gGameExternalOptions.fMercRandomStartSalary || gGameExternalOptions.fMercsOnAssignment != 1) {
        event("roster_random_settings", time);
        return;
    }
    std::uint64_t digest = 14695981039346656037ULL;
    const auto mix = [&](UINT32 value) { digest = (digest ^ value) * 1099511628211ULL; };
    for (unsigned i = 0; i < count; ++i) {
        const auto& profile = gMercProfiles[expected[i]];
        mix(expected[i]);
        if (name) {
            for (auto c : profile.zNickname) {
                mix(c);
                if (!c) break;
            }
        } else mix(profile.uiWeeklySalary);
    }
    event("roster_input", time, int(std::uint32_t(digest >> 32)), int(std::uint32_t(digest)));
    std::stable_sort(expected, expected + count, [name](UINT8 a, UINT8 b) {
        const auto& left = gMercProfiles[a];
        const auto& right = gMercProfiles[b];
        if (name) return std::wcsncmp(left.zNickname, right.zNickname, NICKNAME_LENGTH) > 0;
        return INT32(left.uiWeeklySalary) < INT32(right.uiWeeklySalary);
    });
    if (!std::equal(expected, expected + NUM_PROFILES, AimMercArray)) {
        event("roster_mismatch", time, count);
        return;
    }
    digest = 14695981039346656037ULL;
    for (unsigned i = 0; i < count; ++i) mix(expected[i]);
    event(name ? "names_done" : "prices_done", time, count, 1);
    event("roster_digest", time, int(std::uint32_t(digest >> 32)), int(std::uint32_t(digest)));
}

static int firstProfile = -1;

void contractFrame(Ns time)
{
    if (!std::getenv("JA2_TEST_CONTRACT_SAVE")) return;
    const SOLDIERTYPE* member = nullptr;
    for (unsigned id = 0; id < NUM_PROFILES; ++id) {
        if (gMercProfiles[id].bMercStatus != MERC_HIRED_BUT_NOT_ARRIVED_YET) continue;
        const auto* candidate = FindSoldierByProfileID(static_cast<UINT8>(id), TRUE);
        if (!candidate || !candidate->bActive) continue;
        if (member || candidate->ubProfile != id || candidate->bAssignment != IN_TRANSIT) {
            event("contract_team_failed", time);
            return;
        }
        member = candidate;
    }
    if (!member) {
        event("contract_missing", time);
        return;
    }
    const STRATEGICEVENT* travel = nullptr;
    for (const auto* item = gpEventList; item; item = item->next) {
        if (item->ubCallbackID != EVENT_DELAYED_HIRING_OF_MERC) continue;
        if (travel || item->uiParam != member->ubID || item->ubEventType != ONETIME_EVENT ||
            (item->ubFlags & SEF_DELETION_PENDING)) {
            event("contract_event_failed", time);
            return;
        }
        travel = item;
    }
    event("contract_member", time, member->ubProfile, LaptopSaveInfo.iCurrentBalance);
    event("contract_term", time, member->bTypeOfLastContract, member->iTotalContractLength);
    event("contract_sign", time, member->iTimeCanSignElsewhere, int(gGameExternalOptions.iFirstArrivalDelay));
    event("contract_due", time, int(member->uiTimeSoldierWillArrive), member->iEndofContractTime);
    event("contract_trip", time, member->ubID, travel ? int(travel->uiTimeStamp) : -1);
    UINT32 used[8]{};
    unsigned ids[85]{};
    unsigned count = 0;
    for (auto* group = gpGroupList; group; group = group->next) {
        const unsigned id = group->ubGroupID;
        const UINT32 bit = 1u << (id % 32);
        if (!id || (used[id / 32] & bit)) {
            event("group_duplicate", time);
            return;
        }
        used[id / 32] |= bit;
        ids[count / 3] |= id << (8 * (count % 3));
        ++count;
    }
    event("group_ids", time, int(count), std::memcmp(used, uniqueIDMask, sizeof(used)) == 0);
    for (unsigned i = 0; i < count; i += 3)
        event("group_order", time, int(i), int(ids[i / 3]));
}

int modTitleLength, modLineLength;

bool documentMod()
{
    static const bool active = std::getenv("JA2_TEST_DOCUMENT_MOD") != nullptr;
    return active;
}

void ledgerVisit(Ns time)
{
    enum class Phase { Menu, History, Summary, Records, Files, Open, FileNext, FileBack, ModOpen, Leaving, Reload, Forward, Reverse, Restore, Links, Aim,
                       Price, Ascend, PriceOrder, Prices, Name, Descend, NameOrder, Names,
                       Sort, Faces, Page, Previous, Next, Member, AfterNext, AfterPrevious,
                       AfterRight, AfterLeft, Contact, Contract, Daily, TwoWeeks, Week, Paid, Closed, Return, List, Home, Done };
    static Phase phase = Phase::Menu;
    static const bool hire = std::getenv("JA2_TEST_HIRE") != nullptr;
    static bool second = false;
    static INT32 balance, cost;
    static unsigned seen = 0;
    if (phase == Phase::Done || fNewMailFlag) return;
    if (phase == Phase::History && (!fInHistoryMode || iCurrentHistoryPage != 1 || !pHistoryListHead)) return;
    if (phase == Phase::Summary && (!fInFinancialMode || iCurrentPage != 0)) return;
    if (phase == Phase::Records && (!fInFinancialMode || iCurrentPage != 1 || !pFinanceListHead)) return;
    if (((phase >= Phase::Files && phase <= Phase::ModOpen) || phase == Phase::Reload) &&
        (!fInFilesMode || !pFilesListHead)) return;
    if (phase >= Phase::Open && phase <= Phase::FileBack &&
        (iHighLightFileLine != 0 || !pFilesListHead->fRead || fWaitAFrame ||
         giFilesPage != (phase == Phase::FileNext ? 1 : 0))) return;
    if (phase == Phase::ModOpen && (iHighLightFileLine != 1 || !pFilesListHead->Next ||
        !pFilesListHead->Next->fRead || fWaitAFrame || giFilesPage != 0)) return;
    if (phase == Phase::Leaving && (fInFilesMode || !fInHistoryMode)) return;
    if (phase == Phase::Forward || phase == Phase::Reverse || phase == Phase::Restore) {
        if (fMinizingProgram || fMaximizingProgram) return;
        if (phase == Phase::Reverse) {
            if (guiCurrentLaptopMode != LAPTOP_MODE_FILES || !fInFilesMode || !pFilesListHead) return;
        } else if (guiCurrentLaptopMode != LAPTOP_MODE_HISTORY || !fInHistoryMode || !pHistoryListHead) return;
    }
    if (phase == Phase::Links && (fMaximizingProgram || !gfShowBookmarks || guiCurrentLaptopMode != LAPTOP_MODE_WWW)) return;
    if ((phase == Phase::Aim || phase == Phase::Prices || phase == Phase::Names) &&
        (fLoadPendingFlag || gfShowBookmarks || guiCurrentLaptopMode != LAPTOP_MODE_AIM)) return;
    if ((phase >= Phase::Price && phase <= Phase::PriceOrder) ||
        (phase >= Phase::Name && phase <= Phase::NameOrder)) {
        if (fLoadPendingFlag || guiCurrentLaptopMode != LAPTOP_MODE_AIM_MEMBERS_SORTED_FILES ||
            gubCurrentSortMode != gubOldSortMode || gubCurrentListMode != gubOldListMode) return;
        const bool price = phase == Phase::Ascend || phase == Phase::PriceOrder || phase == Phase::Name;
        const bool ascending = phase == Phase::PriceOrder || phase == Phase::Name || phase == Phase::Descend;
        if (gubCurrentSortMode != (price ? 0 : 12) || gubCurrentListMode != (ascending ? 13 : 14)) return;
    }
    if (phase >= Phase::Sort) {
        const auto mode = phase == Phase::Home ? LAPTOP_MODE_AIM :
                          phase >= Phase::Member && phase <= Phase::Closed ? LAPTOP_MODE_AIM_MEMBERS :
                          phase == Phase::Sort || phase == Phase::List ? LAPTOP_MODE_AIM_MEMBERS_SORTED_FILES :
                          LAPTOP_MODE_AIM_MEMBERS_FACIAL_INDEX;
        if (fLoadPendingFlag || guiCurrentLaptopMode != UINT32(mode)) return;
        if ((phase == Phase::Faces || phase == Phase::Previous) && START_MERC != 0) return;
        if ((phase == Phase::Page || phase == Phase::Next) && START_MERC != 40) return;
        if (phase == Phase::Contact && (gubVideoConferencingMode != 3 || gubVideoConferencingPreviousMode != 3 ||
                                        gfFirstTimeInContactScreen)) return;
        if (phase >= Phase::Contract && phase <= Phase::Week) {
            if (gubContractLength != (phase == Phase::Daily ? 0 : phase == Phase::TwoWeeks ? 2 : 1)) return;
            if (gubVideoConferencingMode != 4 || gubVideoConferencingPreviousMode != 4) return;
            for (const auto id : giContractLengthButton)
                if (id < 0 || size_t(id) >= ButtonList.size() || !ButtonList[id]) return;
        }
        if (phase == Phase::Paid && gubPopUpBoxAction != 2) return;
        if (phase == Phase::Closed && (gubVideoConferencingMode != 0 || gubVideoConferencingPreviousMode != 0)) return;
        if (phase >= Phase::Member && phase <= Phase::Closed) {
            const unsigned index = second || phase == Phase::AfterNext || phase == Phase::AfterRight ? 41 : 40;
            if (index >= MAX_NUMBER_MERCS || AimMercArray[index] >= NUM_PROFILES) {
                event("missing_member", time, index);
                return;
            }
            const auto& entry = gAimAvailability[AimMercArray[index]];
            if (gbCurrentIndex != index || gbCurrentSoldier != entry.ProfilId || gbCurrentSoldierBio != entry.AimBio) return;
        }
    }
    if (++seen < 12) return;
    seen = 0;
    const auto button = [time](const char* name, INT32 id) {
        if (id < 0 || size_t(id) >= ButtonList.size() || !ButtonList[id] ||
            !(ButtonList[id]->uiFlags & BUTTON_ENABLED)) {
            event("ledger_button_missing", time, id);
            return;
        }
        const auto& area = ButtonList[id]->Area;
        event(name, time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
              (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
    };
    const auto record = [time](const char* name, const auto& row) {
        event(name, time, row.ubCode, row.ubSecondCode);
        event("ledger_date", time, int(row.uiDate >> 16), int(row.uiDate & 0xffff));
    };
    if (phase == Phase::Menu) {
        button("history_button", gLaptopButton[4]);
        phase = Phase::History;
    } else if (phase == Phase::History) {
        event("history_page", time, iCurrentHistoryPage, int(pHistoryListHead->uiIdNumber));
        const auto& row = *pHistoryListHead;
        record("history_record", row);
        event("history_sector", time, row.sSectorX, row.sSectorY);
        event("history_level", time, row.bSectorZ, row.ubColor);
        button("finance_button", gLaptopButton[5]);
        phase = Phase::Summary;
    } else if (phase == Phase::Summary) {
        button("ledger_next", giFinanceButton[1]);
        phase = Phase::Records;
    } else if (phase == Phase::Records) {
        event("finance_page", time, iCurrentPage, int(pFinanceListHead->uiIdNumber));
        const auto& row = *pFinanceListHead;
        record("finance_record", row);
        event("finance_amount", time, row.iAmount, row.iBalanceToDate);
        button("dossier_button", gLaptopButton[2]);
        phase = Phase::Files;
    } else if (phase == Phase::Files) {
        const auto& area = pFilesRegions[0];
        event("dossier_new", time, pFilesListHead->ubCode, pFilesListHead->fRead);
        event("dossier_row", time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
              (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
        phase = Phase::Open;
    } else if (phase == Phase::Open) {
        event("dossier_open", time, iHighLightFileLine, pFilesListHead->fRead);
        event("dossier_format", time, int(pFilesListHead->uiIdNumber), pFilesListHead->ubFormat);
        button("dossier_next", giFilesPageButtons[1]);
        phase = Phase::FileNext;
    } else if (phase == Phase::FileNext) {
        event("dossier_second", time, giFilesPage, pFilesListHead->fRead);
        button("dossier_previous", giFilesPageButtons[0]);
        phase = Phase::FileBack;
    } else if (phase == Phase::FileBack) {
        event("dossier_first", time, giFilesPage, pFilesListHead->fRead);
        if (documentMod()) {
            const auto* file = pFilesListHead->Next;
            if (!file || file->Next) std::abort();
            const auto& area = pFilesRegions[1];
            event("mod_new", time, file->ubCode, file->fRead);
            event("mod_row", time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                  (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
            phase = Phase::ModOpen;
            return;
        }
        button("leave_files", gLaptopButton[4]);
        phase = Phase::Leaving;
    } else if (phase == Phase::ModOpen) {
        event("mod_open", time, iHighLightFileLine, pFilesListHead->Next->ubFormat);
        event("mod_draw", time, modTitleLength, modLineLength);
        button("leave_files", gLaptopButton[4]);
        phase = Phase::Leaving;
    } else if (phase == Phase::Leaving) {
        button("return_files", gLaptopButton[2]);
        phase = Phase::Reload;
    } else if (phase == Phase::Reload) {
        event("dossier_reload", time, pFilesListHead->ubCode, pFilesListHead->fRead);
        if (documentMod()) {
            const auto* file = pFilesListHead->Next;
            if (!file || file->Next) std::abort();
            event("mod_reload", time, file->ubCode, file->fRead);
        }
        phase = Phase::Forward;
    } else if (phase == Phase::Forward) {
        event("tab_history", time, int(guiCurrentLaptopMode), iCurrentHistoryPage);
        phase = Phase::Reverse;
    } else if (phase == Phase::Reverse) {
        event("tab_files", time, int(guiCurrentLaptopMode), pFilesListHead->fRead);
        button("minimize_files", gLaptopMinButton[0]);
        phase = Phase::Restore;
    } else if (phase == Phase::Restore) {
        event("restored_history", time, int(guiCurrentLaptopMode), gLaptopProgramStates[2]);
        button("browser_button", gLaptopButton[1]);
        phase = Phase::Links;
    } else if (phase == Phase::Links) {
        const auto& area = gBookmarkMouseRegions[0];
        event("first_bookmark", time, LaptopSaveInfo.iBookMarkList[0], LaptopSaveInfo.fVisitedBookmarkAlready[0]);
        event("open_bookmark", time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
              (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
        phase = Phase::Aim;
    } else if (phase == Phase::Aim) {
        event("browser_ready", time, int(guiCurrentLaptopMode), LaptopSaveInfo.fVisitedBookmarkAlready[0]);
        phase = Phase::Price;
    } else if (phase == Phase::Prices || phase == Phase::Names) {
        rosterResult(time, phase == Phase::Names);
        phase = phase == Phase::Prices ? Phase::Name : Phase::Sort;
    } else if (phase == Phase::Sort) {
        event("sort_ready", time, int(guiCurrentLaptopMode), MAX_NUMBER_MERCS);
        phase = Phase::Faces;
    } else if (phase == Phase::Faces || phase == Phase::Next) {
        const auto& area = gMercFaceMouseRegions[0];
        event("portrait_origin", time, area.RegionTopLeftX, area.RegionTopLeftY);
        if (phase == Phase::Faces) {
            button("next_page", PAGE_BUTTON);
            phase = Phase::Page;
        } else {
            event("open_member", time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                  (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
            phase = Phase::Member;
        }
    } else if (phase == Phase::Page || phase == Phase::Previous) {
        event("portraits", time, int(guiCurrentLaptopMode), START_MERC);
        phase = phase == Phase::Page ? Phase::Previous : Phase::Next;
    } else if (phase >= Phase::Member && phase <= Phase::AfterLeft) {
        event("member", time, int(guiCurrentLaptopMode), gbCurrentIndex);
        if (phase == Phase::Member) {
            button("next_member", giNextButton);
            phase = Phase::AfterNext;
        } else if (phase == Phase::AfterNext) {
            button("previous_member", giPreviousButton);
            phase = Phase::AfterPrevious;
        } else if (phase == Phase::AfterPrevious) phase = Phase::AfterRight;
        else phase = phase == Phase::AfterRight ? Phase::AfterLeft : Phase::Contact;
    } else if (phase >= Phase::Contract && phase <= Phase::Week) {
        const auto& p = gMercProfiles[gbCurrentSoldier];
        UINT32 value = gubContractLength == 0 ? UINT32(INT32(p.sSalary)) :
                       gubContractLength == 1 ? p.uiWeeklySalary : p.uiBiWeeklySalary;
        if (p.bMedicalDeposit) value += p.sMedicalDepositAmount;
        if (gfBuyEquipment) value += p.usOptionalGearCost;
        if (phase == Phase::Contract) event("contact", time, gubVideoConferencingMode, gbCurrentIndex);
        event("duration", time, gubContractLength, UINT32(giContractAmount) == value);
        if (hire && phase == (second ? Phase::Daily : Phase::Week)) {
            balance = LaptopSaveInfo.iCurrentBalance;
            cost = giContractAmount;
            button("authorize", giAuthorizeButton[0]);
            phase = Phase::Paid;
        } else if (phase == Phase::Week) {
            phase = Phase::Closed;
        } else {
            const int index = phase == Phase::Contract ? 0 : phase == Phase::Daily ? 2 : 1;
            button("choose_term", giContractLengthButton[index]);
            phase = index == 0 ? Phase::Daily : index == 2 ? Phase::TwoWeeks : Phase::Week;
        }
    } else if (phase == Phase::Paid) {
        const auto* hired = FindSoldierByProfileID(gbCurrentSoldier, TRUE);
        const auto& last = LaptopSaveInfo.sLastHiredMerc;
        const bool ok = hired && hired->bActive && hired->bTypeOfLastContract == (second ? 0 : 1) &&
                        gMercProfiles[gbCurrentSoldier].bMercStatus == MERC_HIRED_BUT_NOT_ARRIVED_YET &&
                        giIdOfLastHiredMerc == gbCurrentSoldier && last.iIdOfMerc == gbCurrentSoldier &&
                        last.uiArrivalTime != 0 && cost > 0 &&
                        INT64(balance) - cost == LaptopSaveInfo.iCurrentBalance;
        const auto& profile = gMercProfiles[gbCurrentSoldier];
        if (!second) firstProfile = gbCurrentSoldier;
        event("booked", time, gbCurrentSoldier, cost);
        event("deposit", time, GetWorldTotalMin(), profile.bMedicalDeposit ? profile.sMedicalDepositAmount : -1);
        event("account", time, balance, LaptopSaveInfo.iCurrentBalance);
        event("hired", time, hired ? hired->iTotalContractLength : -1, ok);
        contractFrame(time);
        button("accept_receipt", guiPopUpOkButton);
        arrivalPending = !second;
        if (!second && std::getenv("JA2_TEST_TEAM")) {
            second = true;
            phase = Phase::AfterLeft;
        } else phase = Phase::Closed;
    } else if (phase == Phase::Contact || phase == Phase::Closed) {
        if (phase == Phase::Closed && second) {
            const auto& last = LaptopSaveInfo.sLastHiredMerc;
            event("arrival_suppressed", time, last.iIdOfMerc == gbCurrentSoldier, last.fHaveDisplayedPopUpInLaptop);
        }
        event("contact", time, gubVideoConferencingMode, gbCurrentIndex);
        if (phase == Phase::Contact) {
            button("ask_contract", giAuthorizeButton[0]);
            phase = Phase::Contract;
        } else phase = Phase::Return;
    } else if (phase >= Phase::Return) {
        event("aim_back", time, int(guiCurrentLaptopMode));
        phase = phase == Phase::Return ? Phase::List : phase == Phase::List ? Phase::Home : Phase::Done;
    } else {
        const auto region = [time](const char* label, const MOUSE_REGION& area) {
            event(label, time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                  (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
        };
        if (phase == Phase::Price || phase == Phase::Name) {
            rosterCount = MAX_NUMBER_MERCS;
            std::copy_n(AimMercArray, NUM_PROFILES, rosterExpected);
            if (phase == Phase::Price) {
                region("choose_price", gSelectedPriceBoxRegion);
                phase = Phase::Ascend;
            } else {
                region("choose_name", gSelectedNameBoxRegion);
                phase = Phase::Descend;
            }
        } else if (phase == Phase::Ascend) {
            region("choose_ascending", gSelectedAscendBoxRegion);
            phase = Phase::PriceOrder;
        } else if (phase == Phase::Descend) {
            region("choose_descending", gSelectedDescendBoxRegion);
            phase = Phase::NameOrder;
        } else {
            event("order_set", time, gubCurrentSortMode, gubCurrentListMode);
            phase = phase == Phase::PriceOrder ? Phase::Prices : Phase::Names;
        }
    }
}
#endif

void visible(Ns time)
{
#ifdef JA2_TEST_LATE_LOAD_FAILURE
    if (lateLoadFailed && guiCurrentScreen == MSG_BOX_SCREEN && !lateDialogSeen) {
        lateDialogSeen = true;
        event("late_load_dialog", time);
    }
    if (lateLoadFailed && lateDialogSeen && !lateResumed &&
        (guiCurrentScreen == MAP_SCREEN || guiCurrentScreen == GAME_SCREEN)) {
        lateResumed = true;
        event("late_load_resumed", time);
    }
#endif
#ifdef JA2_TEST_LEDGER
    if (arrivalPending && guiCurrentScreen == MSG_BOX_SCREEN &&
        LaptopSaveInfo.sLastHiredMerc.fHaveDisplayedPopUpInLaptop) {
        event("arrival", time, LaptopSaveInfo.sLastHiredMerc.iIdOfMerc == -1, gubVideoConferencingMode == 0);
        arrivalPending = false;
    }
#endif
    static bool options, laptop, firstMap, laptopHelp, mapHelp, loadScreen, slotSelected;
    static int lastFlags = -1;
    static unsigned laptopFrames, mapFrames;
    const bool help = (gHelpScreen.uiFlags & 1) != 0;
    if (drawn == Screen::menu && guiCurrentScreen == MAINMENU_SCREEN) {
#ifdef JA2_TEST_LATE_LOAD_FAILURE
        if (lateLoadFailed && !lateMenuSeen) {
            lateMenuSeen = true;
            event("late_main_menu", time);
        }
#endif
        if (!menu.seen) {
#ifdef JA2_TEST_FADE
            if (const char* action = std::getenv("JA2_TEST_MENU_CLICK")) {
                const unsigned index = std::strcmp(action, "load") == 0 ? 2 : 0;
                if (menu_probe::renders != 1 || !(menu_probe::enabled & (1u << index))) std::abort();
                const auto point = menu_probe::buttons[index];
                event("menu", time, point.x, point.y);
            } else
#endif
                event("menu", time);
        }
        menu.add("menu_start", "menu_end", time);
    } else if (drawn == Screen::load && guiCurrentScreen == SAVE_LOAD_SCREEN) {
        if (!loadScreen) {
            loadScreen = true;
            event("load_screen", time, gbSelectedSaveLocation);
        }
        static UINT16 previousPage;
        if (PAGE_SLOT != previousPage) {
            previousPage = PAGE_SLOT;
            event("save_page", time, PAGE_SLOT, VAL_SLOT_START);
        }
        if (!slotSelected && gbSelectedSaveLocation == 0) {
            slotSelected = true;
            event("slot_selected", time, 0);
        }
    } else if (drawn == Screen::options && guiCurrentScreen == GAME_INIT_OPTIONS_SCREEN && !options) {
        options = true;
        event("options", time);
    } else if (drawn == Screen::laptop && guiCurrentScreen == LAPTOP_SCREEN) {
        if (!laptop) {
            laptop = true;
            laptopFrames = 0;
            ++laptopVisits;
            inbox = opened = closed = false;
            event("laptop", time);
        }
        if (help && !laptopHelp) {
            laptopHelp = true;
            laptopFrames = 0;
            event("laptop_help", time);
        }
        if (!help && !helpBefore && ++laptopFrames == 8) event("laptop_ready", time);
#ifdef JA2_TEST_LEDGER
        if (!help && !helpBefore && laptopFrames >= 16) ledgerVisit(time);
#endif
        if (mail && laptopVisits > 1 && !help && !helpBefore && laptopFrames >= 16) {
            const auto& icon = gNewMailIconRegion;
            if (!inbox && !fNewMailFlag && fUnReadMailFlag && (icon.uiFlags & MSYS_REGION_ENABLED)) {
                inbox = true;
                event("inbox", time, (icon.RegionTopLeftX + icon.RegionBottomRightX) / 2,
                      (icon.RegionTopLeftY + icon.RegionBottomRightY) / 2);
            }
            if (panelProbe && inbox && !opened && laptopVisits == 2) {
                constexpr unsigned visible = MSYS_FASTHELP | MSYS_GOT_BACKGROUND | MSYS_MOUSE_IN_AREA;
                if (!panelSeen && (icon.uiFlags & visible) == visible && icon.FastHelpRect == 0 &&
                    icon.FastHelpText && *icon.FastHelpText) {
                    panelSeen = true;
                    event("mail_hint", time, icon.RegionTopLeftX, icon.RegionTopLeftY);
                } else if (panelSeen && !panelHidden && !(icon.uiFlags & visible)) {
                    panelHidden = true;
                    event("mail_hint_hidden", time);
                }
            }
            if (inbox && !opened && fDisplayMessageFlag && fOldDisplayMessageFlag && giMessageId >= 0) {
                for (auto item = pEmailList; item; item = item->Next) {
                    if (item->iId == giMessageId && item->fRead) {
                        const auto* button = GetButtonPtr(giMessageButton[0]);
                        if (!button || !(button->uiFlags & BUTTON_ENABLED)) std::abort();
                        const auto& area = button->Area;
                        opened = true;
                        event("mail_open", time, giMessageId);
                        if (panelProbe && laptopVisits == 2) {
                            event("letter_text", time, letterWords, static_cast<int>(letterHash));
                            event("letter_bounds", time, iViewerPositionY, iTotalHeight);
                        }
                        event("mail_button", time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                              (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
                        break;
                    }
                }
            }
            if (opened && !closed && !fDisplayMessageFlag && !fOldDisplayMessageFlag) {
                closed = true;
                event("mail_closed", time);
            } else if (panelProbe && closed && laptopVisits == 2 && subjectClicks < 2) {
                if (!subjectRequested) {
                    const auto* button = GetButtonPtr(giSortButton[2]);
                    if (!button || !(button->uiFlags & BUTTON_ENABLED)) return;
                    const auto& area = button->Area;
                    if (fSortSubjectUpwards != subjectClicks) std::abort();
                    subjectRequested = true;
                    event("subject_button", time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                          (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
                } else if (fSortSubjectUpwards != subjectClicks) {
                    int order = 0, ids = 0;
                    for (auto item = pEmailList; item; item = item->Next) {
                        if (item->iId < 0 || item->iId >= 5 || (ids & (1 << item->iId))) std::abort();
                        ids |= 1 << item->iId;
                        order = 10 * order + item->iId + 1;
                        if (item->Next) {
                            const int cmp = std::wcscmp(item->pSubject, item->Next->pSubject);
                            if (fSortSubjectUpwards ? cmp < 0 : cmp > 0) std::abort();
                        }
                    }
                    if (ids != 31) std::abort();
                    expectedMailOrder = order;
                    event("subject_order", time, order, fSortSubjectUpwards);
                    subjectRequested = false;
                    ++subjectClicks;
                }
#ifdef JA2_TEST_FLOWER_GALLERY
            } else if (panelProbe && closed && laptopVisits == 2 && subjectClicks == 2) {
                flowerVisit(time);
#endif
#ifdef JA2_TEST_IMP_PAGE
            } else if (panelProbe && closed && laptopVisits == 2 && subjectClicks == 2) {
                impVisit(time);
#endif
            } else if (panelProbe && closed && laptopVisits == 2 && subjectClicks == 2 &&
                       std::getenv("JA2_TEST_MAIL_DELETE")) {
                enum class Action { Select, Dialog, Result, Done };
                static Action action = Action::Select;
                static bool confirm = false;
                static unsigned frames;
                if (action == Action::Select && !fDeleteMailFlag) {
                    if (expectedMailOrder % 10 != 5) std::abort();
                    const auto& area = pEmailRegions[4];
                    if (!(area.uiFlags & MSYS_REGION_ENABLED)) std::abort();
                    event("delete_row", time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                          (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
                    action = Action::Dialog;
                    frames = 0;
                } else if (action == Action::Dialog && fDeleteMailFlag && ++frames >= 2) {
                    if (iDeleteId != 4) std::abort();
                    const auto* choice = GetButtonPtr(giDeleteMailButton[confirm ? 0 : 1]);
                    if (!choice || !(choice->uiFlags & BUTTON_ENABLED)) std::abort();
                    const auto& area = choice->Area;
                    event(confirm ? "confirm_delete" : "cancel_delete", time,
                          (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                          (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
                    action = Action::Result;
                } else if (action == Action::Result && !fDeleteMailFlag && !fDisplayMessageFlag) {
                    if (confirm && gEmailT[4].EmailType != 0) std::abort();
                    event(confirm ? "mail_removed" : "mail_cancelled", time, iDeleteId);
                    action = confirm ? Action::Done : Action::Select;
                    confirm = true;
                }
            }
        }
    } else if (drawn == Screen::map && guiCurrentScreen == MAP_SCREEN) {
        if (laptop && mail) {
            laptop = false;
            mapFrames = 0;
            firstMap = false;
        }
        if (!firstMap) {
            firstMap = true;
            event("map", time);
        }
        if (help && !mapHelp) {
            mapHelp = true;
            mapFrames = 0;
            event("map_help", time);
        }
        if (help || helpBefore || !readyBefore || gfFadeInitialized || gfFadeIn || gfFadeInDone ||
            gFadeInDoneCallback) return;
        if (++mapFrames < 8) return;
        if (mapFrames == 8) event("map_ready", time);
        const int flags = int(gusMapDisplayColourMode) * 32 + int(fShowMilitia) * 16 +
                          int(fShowItemsFlag) * 8 + int(fShowTownFlag) * 4 + int(fShowMineFlag) * 2 +
                          int(fShowTeamFlag);
        if (lastFlags != flags) {
            lastFlags = flags;
            event("flags", time);
        }
        static unsigned hoverStep = 0, stable = 0;
        static INT16 lastX, lastY;
        if (completed && hoverStep < 2 && gusMouseXPos == (hoverStep ? 1105 : 675) &&
            gusMouseYPos == (hoverStep ? 447 : 272) && gsHighlightSectorX > 0 && gsHighlightSectorY > 0) {
            if (gsHighlightSectorX != lastX || gsHighlightSectorY != lastY) stable = 0;
            lastX = gsHighlightSectorX;
            lastY = gsHighlightSectorY;
            if (++stable == 3) {
                event("sector_hover", time, lastX, lastY);
                ++hoverStep;
                stable = 0;
            }
        } else stable = 0;
        static INT32 sortMethod = 0;
        static BOOLEAN sortDirection = TRUE;
        static const bool team = std::getenv("JA2_TEST_TEAM") != nullptr;
#ifdef JA2_TEST_LEDGER
        static bool navigation = false;
        static INT16 previousRow = -2;
        static int firstMark = -1, secondMark = -1;
#endif
        if ((team || hoverStep == 2) &&
            (sortMethod != giSortStateForMapScreenList || sortDirection != giSortOrderAscending)) {
            sortMethod = giSortStateForMapScreenList;
            sortDirection = giSortOrderAscending;
            event("team_sort", time, sortMethod, sortDirection);
#ifdef JA2_TEST_LEDGER
            if (team) {
                const auto& left = gCharactersList[0];
                const auto& right = gCharactersList[1];
                if (!left.fValid || !right.fValid || gCharactersList[2].fValid ||
                    !left.usSolID->bActive || !right.usSolID->bActive) {
                    event("team_missing", time);
                } else {
                    event("team_order", time, left.usSolID->ubProfile, right.usSolID->ubProfile);
                    event("team_ids", time, left.usSolID->ubID, right.usSolID->ubID);
                    if (sortMethod == 0) {
                        navigation = true;
                        observeArrows = true;
                        auto region = [time](const char* name, const MOUSE_REGION& area) {
                            event(name, time, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                                  (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
                        };
                        region("panel_name", gTeamListNameRegion[1]);
                        region("panel_job", gTeamListAssignmentRegion[1]);
                    }
                }
            }
#endif
        }
#ifdef JA2_TEST_LEDGER
        if (navigation && previousRow != bSelectedInfoChar) {
            previousRow = bSelectedInfoChar;
            const int profile = previousRow >= 0 && previousRow < 2 && gCharactersList[previousRow].fValid
                ? gCharactersList[previousRow].usSolID->ubProfile : -1;
            event("nav_row", time, previousRow, profile);
            firstMark = fSelectedListOfMercsForMapScreen[0];
            secondMark = fSelectedListOfMercsForMapScreen[1];
            event("nav_mark", time, firstMark, secondMark);
        } else if (navigation && (firstMark != fSelectedListOfMercsForMapScreen[0] ||
                                  secondMark != fSelectedListOfMercsForMapScreen[1])) {
            firstMark = fSelectedListOfMercsForMapScreen[0];
            secondMark = fSelectedListOfMercsForMapScreen[1];
            event("panel_mark", time, firstMark, secondMark);
            static unsigned groupStep = 0;
            if (++groupStep == 6) {
                event("panel_arrows", time, arrowMask, arrowErrors);
                observeArrows = false;
            }
        }
#endif
        if (faded > completed && loops > faded) {
            completed = faded;
            event("post_load", time);
#ifdef JA2_TEST_LEDGER
            contractFrame(time);
#endif
        }
        map.add("map_start", "map_end", time);
    }
}

void input(const InputAtom& key)
{
#ifdef JA2_TEST_LATE_LOAD_FAILURE
    if (lateLoadFailed && key.usEvent == KEY_DOWN && key.usParam == 'w') {
        if (guiCurrentScreen == MSG_BOX_SCREEN)
            event("late_dialog_input");
        else if (lateResumed)
            event("late_game_input");
    }
#endif
#ifdef JA2_TEST_LEDGER
    aim_input::input(key, loops);
#endif
    if (guiCurrentScreen == SAVE_LOAD_SCREEN && key.usParam == '2') {
        static bool pressed;
        if (key.usEvent == KEY_DOWN) pressed = true;
        if (key.usEvent == KEY_UP && pressed) {
            pressed = false;
            event("slot_after_two", 0, gbSelectedSaveLocation);
        }
    }
    if (guiCurrentScreen == MAINMENU_SCREEN && key.usEvent == KEY_UP && key.usParam == 'n') event("new");
    if (guiCurrentScreen == GAME_INIT_OPTIONS_SCREEN && key.usEvent == KEY_DOWN && key.usParam == 13)
        event("confirm");
    if (guiCurrentScreen == LAPTOP_SCREEN && key.usEvent == KEY_DOWN && key.usParam == 27 &&
        !(gHelpScreen.uiFlags & 1)) {
        laptopEscape = true;
        event("laptop_escape");
    }
}
}

#ifdef JA2_TEST_RUST_CALLS
#include "message_calls.h"
bool writeRustCalls();
bool checkVideoFrame(const void*, std::size_t, std::size_t);
bool checkVideoEnd();
#ifdef JA2_TEST_LEDGER
unsigned long long eventRecordCalls(bool loading);
unsigned long long fixedNameCalls();
static unsigned long long recordedEvents, restoredEvents;
#endif
extern thread_local unsigned inventoryCalls, soldierStep;
extern thread_local unsigned long long utf16Writes[2];
// Count PrefixRead only while the matching destination is open, after the
// soldier slots and before the mail list. Later map files cannot substitute.
extern thread_local uint32_t profileSteps;
extern thread_local unsigned long long soldierSlots, embeddedPrefixes, mailLists, mapFiles, knowledgeFields, npcLists, savedTables;
extern thread_local unsigned long long completedMailSections;
void resetMailSection();
namespace embedded_calls {
struct Load {
    unsigned long long slots, mail, before, sections;
    HWFILE file;
    unsigned completed, prefixes[3];
    bool active, failed;

    void begin() {
        resetMailSection();
        *this = {};
        active = true;
        slots = soldierSlots;
        mail = mailLists;
        sections = completedMailSections;
    }
    void opened(const char* path, UINT32 mode, HWFILE handle) {
        if (!active || soldierSlots - slots != 1284 || mailLists != mail ||
            !handle || !(mode & FILE_ACCESS_WRITE)) return;
        const char* const names[] = {"TEMP\\finances.dat", "TEMP\\History.dat", "TEMP\\files.dat"};
        if (file || completed >= 3 || !path || std::strcmp(path, names[completed])) {
            failed = true;
            return;
        }
        file = handle;
        before = embeddedPrefixes;
    }
    void closed(HWFILE handle) {
        if (!active || !file || file != handle) return;
        failed |= mailLists != mail || embeddedPrefixes - before != 1;
        prefixes[completed++] = unsigned(embeddedPrefixes - before);
        file = 0;
    }
    void finish() {
        failed |= !active || file || completed != 3 || mailLists - mail != 1 ||
                  completedMailSections - sections != 1;
        active = false;
        if (failed) std::abort();
    }
};
static thread_local Load current;
}
extern "C" HWFILE __real__Z8FileOpenPcjhS_(STR, UINT32, BOOLEAN, STR);
extern "C" HWFILE __wrap__Z8FileOpenPcjhS_(STR path, UINT32 mode, BOOLEAN remove, STR profile) {
    const auto file = __real__Z8FileOpenPcjhS_(path, mode, remove, profile);
    embedded_calls::current.opened(path, mode, file);
    return file;
}
extern "C" void __real__Z9FileClosej(HWFILE);
extern "C" void __wrap__Z9FileClosej(HWFILE file) {
    __real__Z9FileClosej(file);
    embedded_calls::current.closed(file);
}
static std::FILE* fieldLog;
extern "C" BOOLEAN gfProgramIsRunning;

namespace screen_cycle {
enum class Phase { idle, entered, dispatching, waiting, checked };
static thread_local Phase phase;
static thread_local unsigned dispatched, checked, stopped;
static thread_local bool running;

void begin()
{
    if (phase != Phase::idle || stopped || !pthread_equal(pthread_self(), owner)) std::abort();
    phase = Phase::entered;
}

void finish()
{
    if (phase != Phase::checked) std::abort();
    phase = Phase::idle;
    running = gfProgramIsRunning != FALSE;
    if (stopped && running) std::abort();
}

bool write()
{
    auto* out = std::fopen("screen-cycles.dat", "wx");
    if (!out) return false;
    const auto n = std::fprintf(out, "%u %u %u %u\n", dispatched, checked, stopped, unsigned(running));
    return std::fclose(out) == 0 && n > 0;
}
}

extern "C" void __real__ZN3sgp35DispatchQueuedNativeGameMouseEventsEh(BOOLEAN);
extern "C" void __wrap__ZN3sgp35DispatchQueuedNativeGameMouseEventsEh(BOOLEAN extended)
{
    using namespace screen_cycle;
    if (phase != Phase::entered) std::abort();
    phase = Phase::dispatching;
    __real__ZN3sgp35DispatchQueuedNativeGameMouseEventsEh(extended);
    ++dispatched;
    phase = Phase::waiting;
}

extern "C" bool __real__ZN3sgp21NativeInputTerminatedEv();
extern "C" bool __wrap__ZN3sgp21NativeInputTerminatedEv()
{
    using namespace screen_cycle;
    const bool terminal = __real__ZN3sgp21NativeInputTerminatedEv();
    if (phase == Phase::waiting) {
        ++checked;
        if (terminal) stopped = loops;
        phase = Phase::checked;
    }
    return terminal;
}
#endif
#ifdef JA2_TEST_SOUND
struct SDL_AudioStream;
static std::atomic<unsigned long long> submitted{0}, signalBlocks{0}, badBlocks{0};
extern "C" bool __real_SDL_PutAudioStreamData(SDL_AudioStream*, const void*, int);
extern "C" bool __wrap_SDL_PutAudioStreamData(SDL_AudioStream* stream, const void* data, int bytes)
{
    const bool accepted = __real_SDL_PutAudioStreamData(stream, data, bytes);
    if (!accepted || !data || bytes <= 0 || bytes > 8192 || bytes % 8) {
        ++badBlocks;
        return accepted;
    }
    const auto* samples = static_cast<const float*>(data);
    bool signal = false;
    for (int i = 0; i < bytes / 4; ++i) {
        const float v = samples[i];
        if (!(v >= -1.0f && v <= 1.0f)) {
            ++badBlocks;
            return accepted;
        }
        signal |= v != 0.0f;
    }
    if (signal) ++signalBlocks;
    ++submitted;
    return accepted;
}
#endif
#ifdef JA2_TEST_SECTOR_SCROLL
#include "scroll_probe.h"
#ifdef JA2_TEST_FADE
#include "levels_probe.h"
#ifdef JA2_TEST_AUDIO_SOURCES
#include "position_probe.h"
#endif
#endif
#endif
#ifdef JA2_TEST_WARP
#include "native_presentation.h"
#include <limits>
struct SDL_Window;

extern "C" {
void __real_SimulateMouseMovement(UINT32, UINT32);
bool __real__ZN3sgp21NativeLogicalToWindowERKNS_26NativePresentationGeometryEddRdS3_(
    const sgp::NativePresentationGeometry&, double, double, double&, double&) noexcept;
void __real_SDL_WarpMouseInWindow(SDL_Window*, float, float);
}

#ifdef JA2_TEST_RUST_CALLS
unsigned long long inputWarpCalls(unsigned phase);
#endif

namespace warp_test {
static_assert(std::numeric_limits<UINT32>::digits == 32 &&
              !std::numeric_limits<UINT32>::is_signed);
static_assert(sizeof(float) == sizeof(std::uint32_t) &&
              std::numeric_limits<float>::is_iec559 &&
              std::numeric_limits<float>::digits == 24);

struct Row {
    std::uint32_t x, y, wx, wy;
    sgp::NativePresentationGeometry geometry{};
};
enum class Stage { projection, projecting, warp, warping, done, bad };
struct Call {
    Row row;
    Stage stage = Stage::projection;
    std::uint32_t projectedX = 0, projectedY = 0;
};

static Row rows[32]{};
static unsigned used = 0;
static thread_local Call* current = nullptr;

static std::uint32_t bits(float value) {
    std::uint32_t result;
    std::memcpy(&result, &value, sizeof result);
    return result;
}

static bool fitsFloat(double value) {
    constexpr double limit = std::numeric_limits<float>::max();
    return std::isfinite(value) && value >= -limit && value <= limit;
}
}

extern "C" void __wrap_SimulateMouseMovement(UINT32 x, UINT32 y) {
    using namespace warp_test;
    if (!pthread_equal(pthread_self(), owner) || current || used >= sizeof rows / sizeof rows[0])
        std::abort();
    Call call{{x, y, 0, 0}};
#ifdef JA2_TEST_RUST_CALLS
    const auto before0 = inputWarpCalls(0);
    const auto before1 = inputWarpCalls(1);
#endif
    current = &call;
    try {
        __real_SimulateMouseMovement(x, y);
    } catch (...) {
        current = nullptr;
        throw;
    }
    current = nullptr;

#ifdef JA2_TEST_RUST_CALLS
    const auto after0 = inputWarpCalls(0);
    const auto after1 = inputWarpCalls(1);
    if (after0 != before0+1 || after1 != before1+1) std::abort();
#endif
    if (call.stage != Stage::done) std::abort();
    rows[used++] = call.row;
}

extern "C" bool __wrap__ZN3sgp21NativeLogicalToWindowERKNS_26NativePresentationGeometryEddRdS3_(
    const sgp::NativePresentationGeometry& g, double x, double y, double& px, double& py) noexcept {
    using namespace warp_test;
    Call* const call = current;
    if (call) {
        call->row.geometry = g;
        const bool valid = call->stage == Stage::projection &&
            x == static_cast<double>(call->row.x) + 0.5 &&
            y == static_cast<double>(call->row.y) + 0.5 &&
            g.logicalWidth > 0 && g.logicalHeight > 0 &&
            g.windowWidth > 0 && g.windowHeight > 0 &&
            g.pixelWidth > 0 && g.pixelHeight > 0 &&
            g.contentWidth > 0 && g.contentHeight > 0;
        call->stage = valid ? Stage::projecting : Stage::bad;
    }
    const bool ok = __real__ZN3sgp21NativeLogicalToWindowERKNS_26NativePresentationGeometryEddRdS3_(
        g, x, y, px, py);
    if (call) {
        if (call->stage == Stage::projecting && ok && fitsFloat(px) && fitsFloat(py)) {
            call->projectedX = bits(static_cast<float>(px));
            call->projectedY = bits(static_cast<float>(py));
            call->stage = Stage::warp;
        } else {
            call->stage = Stage::bad;
        }
    }
    return ok;
}

extern "C" void __wrap_SDL_WarpMouseInWindow(SDL_Window* window, float x, float y) {
    using namespace warp_test;
    Call* const call = current;
    if (call) {
        const auto bx = bits(x);
        const auto by = bits(y);
        if (call->stage == Stage::warp && window &&
            bx == call->projectedX && by == call->projectedY) {
            call->row.wx = bx;
            call->row.wy = by;
            call->stage = Stage::warping;
        } else {
            call->stage = Stage::bad;
        }
    }
    __real_SDL_WarpMouseInWindow(window, x, y);
    if (call && call->stage == Stage::warping) call->stage = Stage::done;
}

static bool writeWarps() {
    using namespace warp_test;
    auto* file = std::fopen("pointer-warp.dat", "wx");
    if (!file) return false;
    bool ok = true;
    for (unsigned i = 0; i < used; ++i) {
        const Row& r = rows[i];
        const auto& g = r.geometry;
        if (std::fprintf(file, "%u %u %u %u %d %d %d %d %d %d %d %d %d %d\n",
                         r.x, r.y, r.wx, r.wy, g.logicalWidth, g.logicalHeight,
                         g.windowWidth, g.windowHeight, g.pixelWidth, g.pixelHeight,
                         g.contentX, g.contentY, g.contentWidth, g.contentHeight) < 0) {
            ok = false;
            break;
        }
    }
    const int closed = std::fclose(file);
    return ok && closed == 0;
}
#endif
#ifdef JA2_TEST_LAPTOP_CLIP
extern SGPRect LaptopScreenRect;
#ifdef JA2_TEST_RUST_CALLS
unsigned long long inputBarrierCalls();
unsigned long long inputClipCalls(unsigned phase);
unsigned long long inputConfineCalls(unsigned kind);
#endif
static SGPRect laptopClip{};
static unsigned laptopClipCalls;
extern "C" void __real_RestrictMouseCursor(SGPRect*);
extern "C" void __wrap_RestrictMouseCursor(SGPRect* rect)
{
    if (rect != &LaptopScreenRect) {
        __real_RestrictMouseCursor(rect);
        return;
    }
    const auto expected = *rect;
#ifdef JA2_TEST_RUST_CALLS
    const auto before = inputBarrierCalls();
    const auto sets = inputConfineCalls(0);
#endif
    __real_RestrictMouseCursor(rect);
#ifdef JA2_TEST_RUST_CALLS
    if (inputBarrierCalls() != before+1 || inputConfineCalls(0) != sets+1) std::abort();
    const auto query = inputClipCalls(0), corners = inputClipCalls(1), result = inputClipCalls(2);
#endif
    SGPRect actual{};
    GetRestrictedClipCursor(&actual);
#ifdef JA2_TEST_RUST_CALLS
    if (inputClipCalls(0) != query+1 || inputClipCalls(1) != corners+1 || inputClipCalls(2) != result+1)
        std::abort();
    const auto checks = inputConfineCalls(3);
#endif
    if (!IsCursorRestricted() || actual.iLeft != expected.iLeft || actual.iTop != expected.iTop ||
        actual.iRight != expected.iRight || actual.iBottom != expected.iBottom ||
        (laptopClipCalls && (actual.iLeft != laptopClip.iLeft || actual.iTop != laptopClip.iTop ||
         actual.iRight != laptopClip.iRight || actual.iBottom != laptopClip.iBottom))) std::abort();
#ifdef JA2_TEST_RUST_CALLS
    if (inputConfineCalls(3) != checks+1) std::abort();
#endif
    laptopClip = actual;
    ++laptopClipCalls;
}
#endif
#ifdef JA2_TEST_FADE
void intro_probe::playing(INT8 mode) { event("intro", 0, mode); }
#endif

extern "C" int __real_main(int, char**);
extern "C" int __wrap_main(int argc, char** argv)
{
    const auto fd = std::getenv("JA2_TEST_FD");
    if (!fd || !(events = fdopen(std::atoi(fd), "w"))) return 125;
    owner = pthread_self();
    measure = std::getenv("JA2_TEST_MEASURE") != nullptr;
    panelProbe = mail && std::getenv("JA2_TEST_MAIL_HELP") != nullptr;
#ifdef JA2_TEST_RUST_CALLS
    if (measure || !(fieldLog = std::fopen("rust-fields.dat", "wx"))) return 125;
#endif
#ifdef JA2_TEST_LEDGER
    if (!aim_input::start()) return 125;
#endif
    event("start");
    const int rc = __real_main(argc, argv);
#ifdef JA2_TEST_LEDGER
    if (!aim_input::finish()) return 125;
#endif
    event("end", 0, -1, rc);
#ifdef JA2_TEST_FADE
    smk_probe::finish();
    smk_picture::finish();
    bink_picture::finish();
#ifdef JA2_TEST_SECTOR_SCROLL
    levels_probe::finish();
#ifdef JA2_TEST_AUDIO_SOURCES
    position_probe::finish();
#endif
#endif
    playlist_probe::finish();
    if (!fade_probe::finish() || !loading_probe::finish() ||
        !progress_probe::finish() || !menu_probe::finish() || !widget_probe::finish() ||
        !intro_probe::finish() || !player_probe::finish() || !smk_lifetime::finish()) return 125;
#endif
#ifdef JA2_TEST_WARP
    if (!writeWarps()) return 125;
#endif
#ifdef JA2_TEST_SECTOR_SCROLL
    if (const auto* output = std::getenv("JA2_TEST_SECTOR_SCROLL"))
        if (!scroll_test::writeStrip(output)) return 125;
#endif
#ifdef JA2_TEST_LAPTOP_CLIP
    auto* clipFile = std::fopen("laptop-clip.dat", "wx");
    if (!clipFile) return 125;
    const auto wroteClip = std::fprintf(clipFile, "%u %d %d %d %d\n", laptopClipCalls,
        laptopClip.iLeft, laptopClip.iTop, laptopClip.iRight, laptopClip.iBottom);
    if (std::fclose(clipFile) || wroteClip < 0) return 125;
#endif
    if (wrongThread || std::fclose(events)) return 125;
#ifdef JA2_TEST_SOUND
    auto* audioStats = std::fopen("audio.dat", "wx");
    if (!audioStats) return 125;
    const bool wrote = std::fprintf(audioStats, "%llu %llu %llu\n",
                                    submitted.load(), signalBlocks.load(), badBlocks.load()) > 0;
    if (std::fclose(audioStats) || !wrote) return 125;
#endif
#ifdef JA2_TEST_RUST_CALLS
    if (std::fclose(fieldLog) || !screen_cycle::write() || !checkVideoEnd() || !writeRustCalls()) return 125;
#ifdef JA2_TEST_LEDGER
    if (recordedEvents != eventRecordCalls(false) || restoredEvents != eventRecordCalls(true)) return 125;
#endif
#endif
    if (measure) {
        auto* frames = std::fopen("frames.dat", "wx");
        if (!frames) return 125;
        for (auto* sample : {&menu, &map}) {
            for (auto t : sample->times) std::fprintf(frames, "%llu\n", t);
        }
        if (std::fclose(frames)) return 125;
    }
    return rc;
}

#ifdef JA2_TEST_MAIL
extern "C" bool __real__ZN3sgp27DequeueNativeGameMouseEventEP9InputAtom(InputAtom*);
extern "C" bool __wrap__ZN3sgp27DequeueNativeGameMouseEventEP9InputAtom(InputAtom* e)
{
    const bool ok = __real__ZN3sgp27DequeueNativeGameMouseEventEP9InputAtom(e);
    if (ok && panelProbe && (e->usEvent == MOUSE_WHEEL_UP || e->usEvent == MOUSE_WHEEL_DOWN))
        event("wheel", 0, e->usEvent, gsMouseWheelDeltaValue);
    return ok;
}
#endif

extern "C" BOOLEAN __real_DequeueEvent(InputAtom*);
extern "C" BOOLEAN __wrap_DequeueEvent(InputAtom* e)
{
    const auto ok = __real_DequeueEvent(e);
    if (ok) input(*e);
    return ok;
}

extern "C" BOOLEAN __real_DequeueSpecificEvent(InputAtom*, UINT32);
extern "C" BOOLEAN __wrap_DequeueSpecificEvent(InputAtom* e, UINT32 mask)
{
    const auto ok = __real_DequeueSpecificEvent(e, mask);
    if (ok) input(*e);
    return ok;
}

#ifdef JA2_TEST_LEDGER
extern INT8 SquadMovementGroups[NUMBER_OF_SQUADS];
static_assert(NUMBER_OF_SQUADS == 40 && NUMBER_OF_SOLDIERS_PER_SQUAD == 10);

static INT16 sectorSavedIds[NUMBER_OF_SQUADS][NUMBER_OF_SOLDIERS_PER_SQUAD];
static INT8 sectorSavedGroups[NUMBER_OF_SQUADS];
static bool sectorSnapshotValid;

static void sectorSnapshotFile(bool read)
{
    static_assert(sizeof sectorSavedIds == 800 && sizeof sectorSavedGroups == 40);
    auto* file = std::fopen("sector-table.dat", read ? "rb" : "wbx");
    if (!file) std::abort();
    if (read) {
        if (std::fread(sectorSavedIds, sizeof sectorSavedIds, 1, file) != 1 ||
            std::fread(sectorSavedGroups, sizeof sectorSavedGroups, 1, file) != 1 ||
            (firstProfile = std::fgetc(file)) == EOF || firstProfile >= NO_PROFILE ||
            std::fgetc(file) != EOF || std::ferror(file)) std::abort();
        sectorSnapshotValid = true;
    } else if (std::fwrite(sectorSavedIds, sizeof sectorSavedIds, 1, file) != 1 ||
               std::fwrite(sectorSavedGroups, sizeof sectorSavedGroups, 1, file) != 1 ||
               firstProfile < 0 || firstProfile >= NO_PROFILE || std::fputc(firstProfile, file) == EOF) {
        std::abort();
    }
    if (std::fclose(file)) std::abort();
}

static INT16 sectorSlotId(const SOLDIERTYPE* soldier, int row)
{
    if (!soldier)
        return -1;

    for (int id = 0; id < TOTAL_SOLDIERS; ++id)
    {
        if (soldier != &Menptr[id]) continue;
        if (soldier->ubID.i != id || !soldier->bActive || soldier->bAssignment != row) return -2;
        return static_cast<INT16>(id);
    }
    return -2;
}

static bool sectorTeamRestored()
{
    if (!std::getenv("JA2_TEST_SECTOR_SAVE") || !sectorSnapshotValid)
        return false;

    bool valid = std::memcmp(SquadMovementGroups, sectorSavedGroups,
                             sizeof sectorSavedGroups) == 0;
    for (int row = 0; row < NUMBER_OF_SQUADS; ++row)
        for (int slot = 0; slot < NUMBER_OF_SOLDIERS_PER_SQUAD; ++slot)
            if (sectorSlotId(Squad[row][slot], row) != sectorSavedIds[row][slot])
                valid = false;

    return valid && Squad[0][0] && Squad[0][0]->ubProfile == firstProfile;
}

extern "C" {
BOOLEAN __real__Z28SaveSquadInfoToSavedGameFilej(HWFILE);
BOOLEAN __real__Z30LoadSquadInfoFromSavedGameFilePPc(CHAR8**);

BOOLEAN __wrap__Z28SaveSquadInfoToSavedGameFilej(HWFILE file)
{
    if (!std::getenv("JA2_TEST_SECTOR_SAVE"))
        return __real__Z28SaveSquadInfoToSavedGameFilej(file);

    int occupied = 0;
    bool valid = true;
    for (int row = 0; row < NUMBER_OF_SQUADS; ++row)
    {
        for (int slot = 0; slot < NUMBER_OF_SOLDIERS_PER_SQUAD; ++slot)
        {
            const INT16 id = sectorSlotId(Squad[row][slot], row);
            sectorSavedIds[row][slot] = id;
            occupied += id != -1;
            if (id == -2)
                valid = false;
        }
    }
    std::memcpy(sectorSavedGroups, SquadMovementGroups, sizeof sectorSavedGroups);
    valid = valid && occupied == 1 && sectorSavedIds[0][0] >= 0 &&
            Squad[0][0]->ubProfile == firstProfile;

    event("sector_save_table", 0, occupied, valid);
    const BOOLEAN result = __real__Z28SaveSquadInfoToSavedGameFilej(file);
    sectorSnapshotValid = valid && result;
    if (sectorSnapshotValid && std::getenv("JA2_TEST_SECTOR_EXPORT")) sectorSnapshotFile(false);
    return result;
}

BOOLEAN __wrap__Z30LoadSquadInfoFromSavedGameFilePPc(CHAR8** cursor)
{
    if (!std::getenv("JA2_TEST_SECTOR_SAVE"))
        return __real__Z30LoadSquadInfoFromSavedGameFilePPc(cursor);

    const CHAR8* const before = cursor ? *cursor : nullptr;
    bool wasEmpty = true;
    for (int row = 0; row < NUMBER_OF_SQUADS; ++row)
        for (int slot = 0; slot < NUMBER_OF_SOLDIERS_PER_SQUAD; ++slot)
            if (Squad[row][slot])
                wasEmpty = false;

    const BOOLEAN result = __real__Z30LoadSquadInfoFromSavedGameFilePPc(cursor);
    bool valid = false;
    if (result)
    {
        const bool liveValid = sectorTeamRestored();
        const CHAR8* const after = cursor ? *cursor : nullptr;
        if (sectorSnapshotValid && before && after && after - before == 4840)
        {
            constexpr int stride = 12;
            constexpr int tableBytes =
                NUMBER_OF_SQUADS * NUMBER_OF_SOLDIERS_PER_SQUAD * stride;
            valid = std::memcmp(before + tableBytes, sectorSavedGroups,
                                sizeof sectorSavedGroups) == 0;

            for (int row = 0; row < NUMBER_OF_SQUADS; ++row)
            {
                for (int slot = 0; slot < NUMBER_OF_SOLDIERS_PER_SQUAD; ++slot)
                {
                    INT16 id;
                    const int offset = (row * NUMBER_OF_SOLDIERS_PER_SQUAD + slot) * stride;
                    std::memcpy(&id, before + offset, sizeof id);
                    if (id != sectorSavedIds[row][slot])
                        valid = false;
                }
            }
            valid = valid && liveValid;
        }
    }

    event("sector_load_table", 0, wasEmpty, valid);
    return result;
}
}

static bool sectorReady, sectorLoaded, sectorDrawn, sectorVisible, arrivalSeen, arrivalDone;
static int firstMessageX = -1, firstMessageY = -1;
extern "C" BOOLEAN __real__Z18UpdateVideoOverlayP18VIDEO_OVERLAY_DESCjh(VIDEO_OVERLAY_DESC*, UINT32, BOOLEAN);
extern "C" BOOLEAN __wrap__Z18UpdateVideoOverlayP18VIDEO_OVERLAY_DESCjh(
    VIDEO_OVERLAY_DESC* desc, UINT32 id, BOOLEAN force)
{
    const auto ok = __real__Z18UpdateVideoOverlayP18VIDEO_OVERLAY_DESCjh(desc, id, force);
    if (ok && sectorLoaded && !arrivalDone && !loaded && !force && desc &&
        desc->uiFlags == VOVERLAY_DESC_POSITION && id < guiNumVideoOverlays && id < 100 &&
        gVideoOverlays[id].BltCallback == BlitString && std::getenv("JA2_TEST_SECTOR_SAVE")) {
        const auto& row = gVideoOverlays[id];
        if (!row.fAllocated || row.sX != desc->sX || row.sY != desc->sY ||
            row.sX != desc->sLeft || row.sY != desc->sTop) std::abort();
        if (firstMessageX == -1 && pStringS && pStringS->iVideoOverlay == static_cast<INT32>(id)) {
            const int start = SCREEN_HEIGHT - (UsingNewInventorySystem() ? 210 : 150);
            if (row.sX != 2 || row.sY != start - (pStringS->fBeginningOfNewString == TRUE ? 5 : 0))
                std::abort();
            firstMessageX = row.sX;
            firstMessageY = row.sY;
        }
    }
    return ok;
}
static bool sectorFade;
static unsigned sectorAfterFade;
static int sectorPosition() { return gWorldSectorX * 100 + gWorldSectorY; }

extern "C" void __real__Z17HandleEnricoEmailv();
extern "C" void __wrap__Z17HandleEnricoEmailv()
{
    if (!sectorReady || sectorLoaded)
        return __real__Z17HandleEnricoEmailv();
    const auto& state = gStrategicStatus;
    const auto idle = state.ubNumberOfDaysOfInactivity;
    const auto flags = state.usEnricoEmailFlags;
    const auto visits = state.ubNumNewSectorsVisitedToday;
    const bool due = GetWorldDay() > state.usLastDayOfPlayerActivity && GetWorldTotalMin() == 1860;
    __real__Z17HandleEnricoEmailv();
    const bool valid = due && flags == state.usEnricoEmailFlags &&
                       state.ubNumNewSectorsVisitedToday == (visits >= 3);
    event("sector_notice", 0, idle, valid ? int(state.ubNumberOfDaysOfInactivity) : -1);
}

extern "C" void __real__Z28RequestToggleTimeCompressionv();
extern "C" void __wrap__Z28RequestToggleTimeCompressionv()
{
    __real__Z28RequestToggleTimeCompressionv();
    if (!sectorReady || sectorLoaded) return;
    const bool running = IsTimeBeingCompressed() && ClockResolution() == 5 && HasTimeCompressOccured();
    event("sector_start", 0, giTimeCompressMode, running ? int(guiGameSecondsPerRealSecond) : -1);
    sectorLoaded = gfWorldLoaded && gbWorldSectorZ == 0;
    event("sector_loaded", 0, sectorPosition(), sectorLoaded ? int(GetWorldTotalSeconds()) : -1);
    const auto* member = firstProfile >= 0 ? FindSoldierByProfileID(static_cast<UINT8>(firstProfile), TRUE) : nullptr;
    const bool arrived = member && member->bActive && member->sSectorX == gWorldSectorX &&
                         member->sSectorY == gWorldSectorY && member->bSectorZ == gbWorldSectorZ &&
                         member->iTotalContractLength == 7 && gMercProfiles[firstProfile].bMercStatus == 7;
    event("sector_contract", 0, arrived ? int(member->uiTimeOfLastContractUpdate) : -1,
          member ? member->iEndofContractTime : -1);
}

extern "C" UINT32 __real__Z20MainGameScreenHandlev();
extern "C" UINT32 __wrap__Z20MainGameScreenHandlev()
{
    const auto screen = __real__Z20MainGameScreenHandlev();
    sectorDrawn = sectorLoaded && guiCurrentScreen == GAME_SCREEN && screen == GAME_SCREEN;
    return screen;
}
#endif

extern "C" void __real__Z8GameLoopv();
extern "C" void __wrap__Z8GameLoopv()
{
    ++loops;
    drawn = Screen::other;
#ifdef JA2_TEST_LEDGER
    sectorDrawn = false;
#endif
#ifdef JA2_TEST_RUST_CALLS
    screen_cycle::begin();
#endif
    __real__Z8GameLoopv();
#ifdef JA2_TEST_RUST_CALLS
    screen_cycle::finish();
#endif
#ifdef JA2_TEST_LEDGER
    if (sectorLoaded && guiCurrentScreen == FADE_SCREEN) {
        sectorFade = true;
        sectorAfterFade = 0;
    }
    if (map.seen >= Sample::warmup + Sample::count && std::getenv("JA2_TEST_MESSAGES")) {
        static int previous = -1;
        const auto* up = GetButtonPtr(guiMapMessageScrollButtons[0]);
        const auto* down = GetButtonPtr(guiMapMessageScrollButtons[1]);
        if (!up || !down) std::abort();
        const auto& track = gMapMessageScrollBarRegion;
        if (!trackingMessages) {
            const auto savedFilter = gTacticalMsgFilterPriority;
            const auto savedDisabled = fDisableJustForIan;
            const auto savedMode = giTimeCompressMode;
            fDisableJustForIan = FALSE;
            giTimeCompressMode = TIME_COMPRESS_X1;
            auto** tail = &pStringS;
            while (*tail) tail = &(*tail)->pNext;
            for (int accepted : {0, 1}) {
                SetTacticalMessageFilter(accepted ? MSG_DIALOG : MSG_INTERFACE);
                const UINT8 end = gubEndOfMapScreenMessageList;
                ScreenMsg(0x1af1 + accepted, MSG_DIALOG, L"Z%d", accepted);
                const auto* entry = *tail;
                if (entry && (entry->pNext || entry->uiFlags != MSG_DIALOG ||
                              !entry->fBeginningOfNewString || !entry->pString16 ||
                              std::wcscmp(entry->pString16, L"Z1"))) std::abort();
                event("msg_route", 0, static_cast<UINT8>(gubEndOfMapScreenMessageList - end),
                      entry ? entry->usColor : -1);
            }
            gTacticalMsgFilterPriority = savedFilter;
            fDisableJustForIan = savedDisabled;
            giTimeCompressMode = savedMode;
            CHAR16 split[]{L'R', 177, L'S', 0};
            const UINT8 start = gubEndOfMapScreenMessageList;
            MapScreenMessage(208, MSG_INTERFACE, split);
            const UINT8 inserted = static_cast<UINT8>(gubEndOfMapScreenMessageList - start);
            CHAR16 marker[] = L"R%03d";
            int singles = 0;
            for (int i = 0; i < 260; ++i) {
                const UINT8 before = gubEndOfMapScreenMessageList;
                MapScreenMessage(208, MSG_INTERFACE, marker, i);
                if (gubEndOfMapScreenMessageList == static_cast<UINT8>(before + 1)) ++singles;
            }
            event("msg_flow", 0, inserted, singles);
            event("msg_ready", 0, MAX_MESSAGES_ON_MAP_BOTTOM, GetRangeOfMapScreenMessages());
            event("msg_start", 0, gubStartOfMapScreenMessageList, gubCurrentMapMessageString);
            const auto button = [](const char* name, const MOUSE_REGION& area) {
                event(name, 0, (area.RegionTopLeftX + area.RegionBottomRightX) / 2,
                      (area.RegionTopLeftY + area.RegionBottomRightY) / 2);
            };
            button("msg_up", up->Area);
            button("msg_down", down->Area);
            event("msg_track", 0, (track.RegionTopLeftX + track.RegionBottomRightX) / 2, track.RegionTopLeftY);
            trackingMessages = true;
        } else if (displayedMessage != previous && displayedMessage == gubFirstMapscreenMessageIndex) {
            previous = displayedMessage;
            event("msg_state", 0, previous, sliderOffset);
            const int enabled = !!(up->uiFlags & BUTTON_ENABLED) + 2*!!(down->uiFlags & BUTTON_ENABLED)
                                + 4*!!(track.uiFlags & MSYS_REGION_ENABLED);
            event("msg_ring", 0, gubCurrentMapMessageString, enabled);
        }
    }
    if (!sectorReady && map.seen >= Sample::warmup + Sample::count && std::getenv("JA2_TEST_FIRST_SECTOR")) {
#ifdef JA2_TEST_RUST_CALLS
        if (fixedNameCalls() != 680) std::abort();
#endif
        sectorReady = true;
        event("sector_ready", 0, giTimeCompressMode, int(GetWorldTotalSeconds()));
        if (std::getenv("JA2_TEST_TIME_BUTTON"))
            event("sector_button", 0, (gMapPauseRegion.RegionTopLeftX + gMapPauseRegion.RegionBottomRightX) / 2,
                  (gMapPauseRegion.RegionTopLeftY + gMapPauseRegion.RegionBottomRightY) / 2);
    }
#endif
    drawn = Screen::other;
}

#ifdef JA2_TEST_WORLD_CLOCK
extern "C" void __real__Z11UpdateClockv();
extern "C" void __wrap__Z11UpdateClockv()
{
    enum class Phase { Ready, Running, Paused, Mask, Held, Resume, Done };
    static Phase phase = Phase::Ready;
    static UINT32 start = 0, pausedAt = 0, heldAt = 0, unpausedAt = 0;
    if (phase == Phase::Done || map.seen < Sample::warmup + Sample::count) {
        __real__Z11UpdateClockv();
        return;
    }
    const auto fail = [](int code) {
        phase = Phase::Done;
        event("clock_failed", 0, -1, code);
    };
    if (guiCurrentScreen != MAP_SCREEN || !fInMapMode || PauseStateLocked()) {
        __real__Z11UpdateClockv();
        fail(1);
        return;
    }
    if (phase == Phase::Ready) {
        PauseGame();
        __real__Z11UpdateClockv();
        start = GetWorldTotalSeconds();
        if (start >= INT32_MAX) { fail(2); return; }
        SetGameSecondsPerSecond(1);
        SetClockResolutionPerSecond(2);
        UnPauseGame();
        phase = Phase::Running;
        event("clock_start", 0, -1, int(start));
        return;
    }
    __real__Z11UpdateClockv();
    const UINT32 seconds = GetWorldTotalSeconds();
    if (seconds < start || seconds > start + 1 || GetWorldDay() != seconds / 86400 ||
        GetWorldHour() != seconds / 3600 % 24 || GetWorldMinutesInDay() != seconds / 60 % 1440) {
        fail(3);
        return;
    }
    if (phase == Phase::Running) {
        if (GamePaused() || ClockResolution() != 2) { fail(4); return; }
        if (seconds == start) return;
        event("clock_step", 0, -1, int(seconds));
        PauseGame();
        pausedAt = GetJA2Clock();
        phase = Phase::Paused;
        return;
    }
    if (phase == Phase::Mask && gfPauseDueToPlayerGamePause) {
        if (!GamePaused() || !gfPauseClock || !gfIgnoreScrolling || !fClockMouseRegionCreated ||
            iPausedPopUpBox < 0 || !usPausedActualWidth || !usPausedActualHeight) { fail(6); return; }
        heldAt = GetJA2Clock();
        unpausedAt = GetJA2NoPauseClock();
        phase = Phase::Held;
        event("clock_mask", 0, 1, int(seconds));
        return;
    }
    if (phase == Phase::Held) {
        if (!gfPauseDueToPlayerGamePause || !gfPauseClock || !gfIgnoreScrolling ||
            !GamePaused() || iPausedPopUpBox < 0 || GetJA2Clock() != heldAt) { fail(7); return; }
        if (GetJA2NoPauseClock() - unpausedAt >= 150) {
            phase = Phase::Resume;
            event("clock_frozen", 0, 1, int(seconds));
        }
        return;
    }
    if (phase == Phase::Resume) {
        if (gfPauseDueToPlayerGamePause) return;
        if (GamePaused() || gfPauseClock || gfIgnoreScrolling || iPausedPopUpBox != -1 ||
            !gfJustFinishedAPause || !fClockMouseRegionCreated) { fail(8); return; }
        phase = Phase::Done;
        event("clock_unmask", 0, 0, int(seconds));
        return;
    }
    if (!GamePaused() || seconds != start + 1) { fail(5); return; }
    if (phase == Phase::Mask) return;
    if (GetJA2Clock() - pausedAt >= 1100) {
        event("clock_paused", 0, -1, int(seconds));
        phase = std::getenv("JA2_TEST_PLAYER_PAUSE") ? Phase::Mask : Phase::Done;
    }
}
#endif

extern "C" UINT32 __real__Z20MainMenuScreenHandlev();
extern "C" UINT32 __wrap__Z20MainMenuScreenHandlev()
{
    const bool splash = guiSplashFrameFade != 0;
#ifdef JA2_TEST_FADE
    const menu_probe::Before before;
    if (!splash) widget_probe::beginFrame();
#endif
    const auto screen = __real__Z20MainMenuScreenHandlev();
#ifdef JA2_TEST_FADE
    if (!splash) widget_probe::endFrame();
    before.after(screen);
#endif
    if (!splash && !gfMainMenuScreenEntry && !fInitialRender) drawn = Screen::menu;
    return screen;
}

extern "C" UINT32 __real__Z27GameInitOptionsScreenHandlev();
extern "C" UINT32 __wrap__Z27GameInitOptionsScreenHandlev()
{
    const auto screen = __real__Z27GameInitOptionsScreenHandlev();
    if (!gfGIOScreenEntry) drawn = Screen::options;
    return screen;
}

#if defined(JA2_TEST_MAIL) || defined(JA2_TEST_LEDGER)
extern "C" UINT16 __real__Z23IanDisplayWrappedStringttthihPwhhj(
    UINT16, UINT16, UINT16, UINT8, INT32, UINT8, STR16, UINT8, BOOLEAN, UINT32);
extern "C" UINT16 __wrap__Z23IanDisplayWrappedStringttthihPwhhj(
    UINT16 x, UINT16 y, UINT16 width, UINT8 gap, INT32 font, UINT8 color,
    STR16 text, UINT8 background, BOOLEAN dirty, UINT32 flags)
{
#ifdef JA2_TEST_MAIL
    if (panelProbe && laptopVisits == 2 && inbox && !opened && fDisplayMessageFlag &&
        giMessageId == 4 && width == 403 && gap == 2) {
        for (auto p = text; ; ++p) {
            letterHash = (letterHash ^ static_cast<uint32_t>(*p)) * 16777619u;
            ++letterWords;
            if (!*p) break;
        }
    }
#endif
    const auto height = __real__Z23IanDisplayWrappedStringttthihPwhhj(
        x, y, width, gap, font, color, text, background, dirty, flags);
#ifdef JA2_TEST_LEDGER
    if (documentMod() && fInFilesMode && iHighLightFileLine == 1 && text && height &&
        width == 358 && gap == 2 && color == 2 && !background) {
        const auto length = std::wcslen(text);
        if (std::wcscmp(text, L"JA2 Dokumentprobe Grüße 101") == 0) modTitleLength = int(length);
        if (length == 257 && text[256] == L'Z') {
            for (int i = 0; i < 256; ++i) if (text[i] != L"abc "[i % 4]) std::abort();
            modLineLength = int(length);
        }
    }
#endif
    return height;
}
#endif

#ifdef JA2_TEST_MAIL
extern "C" void __real__Z11HandleEmailv();
extern "C" void __wrap__Z11HandleEmailv()
{
    const bool clicked = fOpenMostRecentUnReadFlag == TRUE;
    if (clicked) event("mail_click");
    __real__Z11HandleEmailv();
    if (clicked && fOpenMostRecentUnReadFlag != FALSE) std::abort();
}
#endif

extern "C" UINT32 __real__Z18LaptopScreenHandlev();
extern "C" UINT32 __wrap__Z18LaptopScreenHandlev()
{
    helpBefore = (gHelpScreen.uiFlags & 1) != 0;
    const auto screen = __real__Z18LaptopScreenHandlev();
    if (laptopEscape) {
        event(fExitingLaptopFlag ? "leave" : "dismissed");
        laptopEscape = false;
    }
    if (!gfEnterLapTop && fCurrentlyInLaptop && !fExitingLaptopFlag) drawn = Screen::laptop;
    return screen;
}

extern "C" UINT32 __real__Z15MapScreenHandlev();
extern "C" UINT32 __wrap__Z15MapScreenHandlev()
{
    readyBefore = fInMapMode && !gfFirstMapscreenFrame;
    helpBefore = (gHelpScreen.uiFlags & 1) != 0;
    const auto screen = __real__Z15MapScreenHandlev();
    if (fInMapMode) drawn = Screen::map;
    return screen;
}

extern "C" UINT32 __real__Z20SaveLoadScreenHandlev();
extern "C" UINT32 __wrap__Z20SaveLoadScreenHandlev()
{
    const auto screen = __real__Z20SaveLoadScreenHandlev();
    if (!gfSaveGame && !gfSaveLoadScreenEntry) drawn = Screen::load;
    return screen;
}

extern "C" bool __real__ZN3sgp15SDLPresentation10Present565EPKvmm(
    sgp::SDLPresentation*, const void*, std::size_t, std::size_t);
extern "C" bool __wrap__ZN3sgp15SDLPresentation10Present565EPKvmm(
    sgp::SDLPresentation* self, const void* pixels, std::size_t bytes, std::size_t pitch)
{
    const bool ok = __real__ZN3sgp15SDLPresentation10Present565EPKvmm(self, pixels, bytes, pitch);
#ifdef JA2_TEST_RUST_CALLS
    if (!ok || !checkVideoFrame(pixels, bytes, pitch)) std::abort();
#endif
    if (!pthread_equal(owner, pthread_self())) {
        wrongThread = true;
    } else if (ok) {
        const auto time = measure ? now(CLOCK_MONOTONIC) : 0;
        ++presented;
#ifdef JA2_TEST_SECTOR_SCROLL
        scroll_test::presented();
#endif
#ifdef JA2_TEST_LEDGER
        if (sectorDrawn && !sectorVisible && guiCurrentScreen == GAME_SCREEN) {
            sectorVisible = true;
            event("sector_frame", time, sectorPosition(), gfWorldLoaded && !gbWorldSectorZ && !fInMapMode);
        }
        if (sectorDrawn && sectorFade && guiCurrentScreen == GAME_SCREEN &&
            (!loaded || (faded && loops > faded)) && ++sectorAfterFade == 3) {
            const auto* member = firstProfile >= 0 ? FindSoldierByProfileID(static_cast<UINT8>(firstProfile), TRUE) : nullptr;
            int index = -1, occupied = 0;
            for (int i = 0; i < NUMBER_OF_SQUADS; ++i) {
                for (int j = 0; j < NUMBER_OF_SOLDIERS_PER_SQUAD; ++j) {
                    const auto* entry = Squad[i][j];
                    if (!entry) continue;
                    ++occupied;
                    if (entry == member && member->bAssignment == i)
                        index = i * NUMBER_OF_SOLDIERS_PER_SQUAD + j;
                }
            }
            event("sector_squad", time, index, occupied);
            const bool visibleSector = gfWorldLoaded && !gbWorldSectorZ && !fInMapMode;
            if (loaded && std::getenv("JA2_TEST_SECTOR_SAVE")) {
                completed = faded;
                event("post_load", time, sectorPosition(), visibleSector && sectorTeamRestored());
            } else {
                event("sector_stable", time, sectorPosition(), visibleSector);
            }
        }
        if (sectorDrawn && sectorAfterFade >= 3 && !arrivalDone && !loaded && std::getenv("JA2_TEST_SECTOR_SAVE")) {
            if (gfHandleHeli && !arrivalSeen) {
                arrivalSeen = true;
                event("sector_arrival", time, sectorPosition(), 1);
            }
            if (!gfTacticalDoHeliRun && !gfHandleHeli && gCurrentUIMode != LOCKUI_MODE &&
                !(gTacticalStatus.uiFlags & ENGAGED_IN_CONV) && !gfFadeInitialized && !gfFadeIn) {
                arrivalDone = true;
                event("sector_message", time, firstMessageX, firstMessageY);
                event("sector_control", time, sectorPosition(), arrivalSeen);
#ifdef JA2_TEST_SECTOR_SCROLL
#ifdef JA2_TEST_FADE
                if (std::getenv("JA2_TEST_AUDIO_POINTS")) levels_probe::capture();
#ifdef JA2_TEST_AUDIO_SOURCES
                if (std::getenv("JA2_TEST_AUDIO_SOURCES")) position_probe::capture();
#endif
#endif
                if (std::getenv("JA2_TEST_SECTOR_SCROLL")) scroll_test::arm();
#endif
            }
        }
#endif
        visible(time);
    } else {
        ++failures;
    }
    return ok;
}

#ifdef JA2_TEST_LEDGER
#ifdef JA2_TEST_RUST_CALLS
extern "C" BOOLEAN __real__Z30SaveStrategicEventsToSavedGamej(HWFILE);
extern "C" BOOLEAN __wrap__Z30SaveStrategicEventsToSavedGamej(HWFILE file)
{
    unsigned long long count = 0;
    for (auto* item = gpEventList; item; item = item->next) ++count;
    const auto before = eventRecordCalls(false);
    const auto ok = __real__Z30SaveStrategicEventsToSavedGamej(file);
    if (!ok || eventRecordCalls(false) - before != count) std::abort();
    recordedEvents += count;
    return ok;
}

extern "C" BOOLEAN __real__Z32LoadStrategicEventsFromSavedGamePPc(CHAR8**);
extern "C" BOOLEAN __wrap__Z32LoadStrategicEventsFromSavedGamePPc(CHAR8** buffer)
{
    const auto* start = *buffer;
    const auto before = eventRecordCalls(true);
    const auto ok = __real__Z32LoadStrategicEventsFromSavedGamePPc(buffer);
    if (!ok || *buffer - start < 4) std::abort();
    UINT32 count;
    std::memcpy(&count, start, sizeof(count));
    if (eventRecordCalls(true) - before != count ||
        std::size_t(*buffer - start) != sizeof(count) + sizeof(STRATEGICEVENT) * count) std::abort();
    restoredEvents += count;
    return ok;
}
#endif

extern "C" BOOLEAN __real__Z37LoadMapScreenMessagesFromSaveGameFilePPc(CHAR8** buffer);
extern "C" BOOLEAN __wrap__Z37LoadMapScreenMessagesFromSaveGameFilePPc(CHAR8** buffer)
{
    const auto* start = *buffer;
    const auto ok = __real__Z37LoadMapScreenMessagesFromSaveGameFilePPc(buffer);
    if (std::getenv("JA2_TEST_CONTRACT_SAVE")) {
        const auto* end = *buffer;
        const bool empty = ok && end - start == 3 + 256 * 4 &&
                           std::all_of(start + 3, end, [](CHAR8 byte) { return byte == 0; });
        event("empty_messages", 0, 256, empty);
    }
    return ok;
}
#endif

extern "C" BOOLEAN __real__Z8SaveGameiPwm(int, STR16, std::size_t);
extern "C" BOOLEAN __wrap__Z8SaveGameiPwm(int slot, STR16 description, std::size_t capacity)
{
    event("save_before", 0, slot);
#ifdef JA2_TEST_LEDGER
    contractFrame(0);
#endif
#ifdef JA2_TEST_RUST_CALLS
    knowledgeFields = 0;
    const auto filesBefore = mapFiles;
    const auto before = utf16Writes[0];
    message_calls::current.begin(false);
#endif
    const auto rc = __real__Z8SaveGameiPwm(slot, description, capacity);
#ifdef JA2_TEST_RUST_CALLS
    const auto messages = message_calls::current.finish();
    if (rc && (knowledgeFields != 11 || mapFiles - filesBefore < 256)) std::abort();
    if (rc) std::fprintf(fieldLog, "save %llu %u\n", utf16Writes[0] - before, messages);
#endif
    event("save_return", 0, slot, rc);
    return rc;
}

#ifdef JA2_TEST_RUST_CALLS
// A sector error deliberately returns TRUE. Distinguish that exit from a
// restored world using the reader and dialog, not the result or table count.
namespace world_calls {
struct Load {
    bool active, failed;
    unsigned dialogs, progress, ai, schedules;
    void begin() {
        if (active) std::abort();
        *this = {};
        active = true;
    }
    bool finish(BOOLEAN rc) {
        active = false;
        if (failed || dialogs) {
            if (!rc || !failed || dialogs != 1 || savedTables != 54 || progress || ai || schedules)
                std::abort();
            return true;
        }
        // The only completed inventory check returning FALSE is a rejected IPQ.
        if (inventoryCalls || rc || savedTables == 69) {
            if (savedTables != (rc ? 71u : 69u) || progress != 5 || !ai || !schedules ||
                (inventoryCalls != 2 && !(rc && inventoryCalls == 1))) std::abort();
        }
        return false;
    }
};
static thread_local Load current;
}
extern "C" BOOLEAN __real__Z46LoadCurrentSectorsInformationFromTempItemsFilev();
extern "C" BOOLEAN __wrap__Z46LoadCurrentSectorsInformationFromTempItemsFilev()
{
    const auto rc = __real__Z46LoadCurrentSectorsInformationFromTempItemsFilev();
    if (world_calls::current.active && savedTables == 54 && !rc) world_calls::current.failed = true;
    return rc;
}
extern "C" void __real__Z41InitExitGameDialogBecauseFileHackDetectedv();
extern "C" void __wrap__Z41InitExitGameDialogBecauseFileHackDetectedv()
{
    if (world_calls::current.active) ++world_calls::current.dialogs;
    __real__Z41InitExitGameDialogBecauseFileHackDetectedv();
}
extern "C" void __real__Z32SetRelativeStartAndEndPercentagehttPw(UINT8, UINT16, UINT16, STR16);
extern "C" void __wrap__Z32SetRelativeStartAndEndPercentagehttPw(UINT8 id, UINT16 start, UINT16 end, STR16 text)
{
    if (world_calls::current.active && savedTables >= 54 && text && !std::wcscmp(text, L"Final Checks..."))
        ++world_calls::current.progress;
    __real__Z32SetRelativeStartAndEndPercentagehttPw(id, start, end, text);
}
extern "C" BOOLEAN __real__Z6InitAIv();
extern "C" BOOLEAN __wrap__Z6InitAIv()
{
    if (world_calls::current.active && savedTables >= 54) ++world_calls::current.ai;
    return __real__Z6InitAIv();
}
extern "C" void __real__Z13PostSchedulesv();
extern "C" void __wrap__Z13PostSchedulesv()
{
    if (world_calls::current.active && savedTables >= 54) ++world_calls::current.schedules;
    __real__Z13PostSchedulesv();
}
#endif

extern "C" BOOLEAN __real__Z13LoadSavedGamei(int);
extern "C" BOOLEAN __wrap__Z13LoadSavedGamei(int slot)
{
    event("load_before", 0, slot);
#ifdef JA2_TEST_LEDGER
    const bool sectorSeed = std::getenv("JA2_TEST_SECTOR_SEED") != nullptr;
    if (sectorSeed) sectorSnapshotFile(true);
#endif
#ifdef JA2_TEST_RUST_CALLS
    world_calls::current.begin();
    inventoryCalls = soldierStep = 0;
    profileSteps = 0;
    knowledgeFields = npcLists = savedTables = 0;
    const auto filesBefore = mapFiles;
    const auto before = utf16Writes[1];
    message_calls::current.begin(true);
    embedded_calls::current.begin();
#ifdef JA2_TEST_LEDGER
    // A sector exit or IPQ rejection has already decoded ten fixed names.
    // Account for them before the next controlled attempt.
    static unsigned long long exitNames;
    const bool sectorSave = std::getenv("JA2_TEST_SECTOR_SAVE") != nullptr;
    const auto namesBefore = (sectorSeed ? 340u : 690u) + exitNames;
    if (sectorSave && fixedNameCalls() != namesBefore) std::abort();
#endif
#endif
    const auto rc = __real__Z13LoadSavedGamei(slot);
#ifdef JA2_TEST_LATE_LOAD_FAILURE
    RecordLateLoadResult(rc);
#endif
#ifdef JA2_TEST_RUST_CALLS
    const auto messages = message_calls::current.finish();
    const bool exitDialog = world_calls::current.finish(rc);
    const bool rejected = !rc && savedTables == 69;
    if (rc || rejected) {
        if (profileSteps || soldierStep || npcLists != 2 || knowledgeFields != 11 || mapFiles - filesBefore < 256) std::abort();
        auto& files = embedded_calls::current;
        files.finish();
        const char* action = rejected ? "ipq-rejected" : inventoryCalls == 2 ? "load-ipq" : "load";
        std::fprintf(fieldLog, "%s %llu %u %u %u %u\n", action, utf16Writes[1] - before, messages,
                     files.prefixes[0], files.prefixes[1], files.prefixes[2]);
    }
#ifdef JA2_TEST_LEDGER
    if (sectorSave && (exitDialog || rejected)) {
        if (fixedNameCalls() != namesBefore + 10) std::abort();
        exitNames += 10;
    }
#endif
    if (exitDialog) {
        event("sector_exit", 0, slot, rc);
        event("load_return", 0, slot, rc);
        return rc;
    }
#endif
    if (rc) ++loaded;
#ifdef JA2_TEST_LATE_LOAD_FAILURE
    if (!rc) lateLoadFailed = true;
#endif
#ifdef JA2_TEST_LEDGER
    if (rc && sectorSeed) {
        sectorLoaded = gfWorldLoaded && gbWorldSectorZ == 0 && sectorPosition() == 901;
        arrivalDone = true;
    }
#endif
    event("load_return", 0, slot, rc);
    return rc;
}

extern "C" BOOLEAN __real__Z11DoQuickLoadv();
extern "C" BOOLEAN __wrap__Z11DoQuickLoadv()
{
    const auto rc = __real__Z11DoQuickLoadv();
    event("quick_load", 0, -1, rc);
    return rc;
}

extern "C" void __real__Z16UnLockPauseStatev();
extern "C" void __wrap__Z16UnLockPauseStatev()
{
    if (inLoadFade) ++unlocks;
    __real__Z16UnLockPauseStatev();
}

extern "C" void __real__Z11UnPauseGamev();
extern "C" void __wrap__Z11UnPauseGamev()
{
    if (inLoadFade) ++unpauses;
    __real__Z11UnPauseGamev();
}

extern "C" BOOLEAN __real__Z20HandleFadeInCallbackv();
extern "C" BOOLEAN __wrap__Z20HandleFadeInCallbackv()
{
    const bool loadFade = gFadeInDoneCallback == DoneFadeInForSaveLoadScreen;
    inLoadFade = loadFade;
    unlocks = unpauses = 0;
    const auto rc = __real__Z20HandleFadeInCallbackv();
    inLoadFade = false;
    if (loaded && loadFade && rc) {
        if (!std::getenv("JA2_TEST_SECTOR_SAVE") && (unlocks != 1 || unpauses != 1))
            event("missing_unpause");
        faded = loops;
        event("load_fade", 0, -1, rc);
    }
    return rc;
}
