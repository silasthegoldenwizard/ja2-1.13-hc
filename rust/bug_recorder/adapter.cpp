// Only the separate diagnostic link wraps SDL. All callbacks run on its main thread.
#include <SDL3/SDL.h>
#include <cstdint>
#include <cstring>
#include <sys/resource.h>

extern std::uint32_t guiCurrentScreen;
extern std::int16_t gWorldSectorX, gWorldSectorY;
extern std::int8_t gbWorldSectorZ;
extern std::uint32_t GetWorldTotalSeconds();

extern "C" {
int __real_main(int, char**);
bool __real_SDL_PollEvent(SDL_Event*);
bool __real_SDL_UpdateWindowSurface(SDL_Window*);
void recorder_event(unsigned kind, int a, int b, int c, unsigned screen);
int recorder_save(const char*, SDL_Window*, unsigned, int, int, int, unsigned, long, long);
bool recorder_image(SDL_Window* w, const char* path) {
    auto* surface = SDL_GetWindowSurface(w);
    return surface && SDL_SavePNG(surface, path);
}
}

static const char* profile;
static bool held;
static SDL_WindowID noticeWindow;
static Uint64 until;
static char title[512];

extern "C" int __wrap_main(int argc, char** argv) {
    if (argc > 1 && !std::strcmp(argv[1], "--bug-recorder")) {
        std::memmove(argv+1, argv+2, (argc-1)*sizeof(*argv));
        --argc;
        for (int i=1; i+1<argc; ++i)
            if (!std::strcmp(argv[i], "--profile")) profile = argv[i+1];
    }
    return __real_main(argc, argv);
}

static void save(SDL_Window* w) {
    rusage usage{};
    getrusage(RUSAGE_SELF, &usage);
    const long cpu = (usage.ru_utime.tv_sec + usage.ru_stime.tv_sec)*1000
        + (usage.ru_utime.tv_usec + usage.ru_stime.tv_usec)/1000;
    const int result = recorder_save(profile,w,guiCurrentScreen,gWorldSectorX,gWorldSectorY,
                                    gbWorldSectorZ,GetWorldTotalSeconds(),cpu,usage.ru_maxrss);
    if (!noticeWindow) SDL_strlcpy(title, SDL_GetWindowTitle(w), sizeof(title));
    noticeWindow = SDL_GetWindowID(w);
    until = SDL_GetTicks()+4000;
    SDL_SetWindowTitle(w, result==1 ? "JA2 - Fehlerbericht gespeichert" :
                          result==2 ? "JA2 - Bericht ohne Einzelbild gespeichert" :
                          result==3 ? "JA2 - BugReports voll (100 Berichte)" :
                                      "JA2 - Fehlerbericht konnte nicht gespeichert werden");
}

extern "C" bool __wrap_SDL_UpdateWindowSurface(SDL_Window* w) {
    const bool ok = __real_SDL_UpdateWindowSurface(w);
    if (profile && ok) recorder_event(0,0,0,0,guiCurrentScreen);
    return ok;
}

extern "C" bool __wrap_SDL_PollEvent(SDL_Event* e) {
    if (!profile || !e) return __real_SDL_PollEvent(e);
    if (noticeWindow && SDL_GetTicks() >= until) {
        if (auto* w=SDL_GetWindowFromID(noticeWindow)) SDL_SetWindowTitle(w,title);
        noticeWindow=0;
    }
    while (__real_SDL_PollEvent(e)) {
        if (e->type==SDL_EVENT_WINDOW_FOCUS_LOST) held=false;
        auto* w=SDL_GetKeyboardFocus();
        if (!w || SDL_GetWindowFromEvent(e)!=w) return true;
        switch (e->type) {
        case SDL_EVENT_KEY_DOWN:
        case SDL_EVENT_KEY_UP: {
            const auto& k=e->key;
            const bool down=e->type==SDL_EVENT_KEY_DOWN;
            if (k.scancode==SDL_SCANCODE_F12 &&
                (held || (down && (k.mod&SDL_KMOD_CTRL) && (k.mod&SDL_KMOD_SHIFT)))) {
                if (down && !held && !k.repeat) save(w);
                held=down;
                continue;
            }
            // Never store typed characters, text events or clipboard contents.
            if (!k.repeat && !SDL_TextInputActive(w)) {
                const int code=k.scancode;
                const bool special=(code>=SDL_SCANCODE_F1 && code<=SDL_SCANCODE_UP)
                                  || code==SDL_SCANCODE_ESCAPE;
                recorder_event(1, special ? code : 0,down,0,guiCurrentScreen);
            }
            break;
        }
        case SDL_EVENT_MOUSE_BUTTON_DOWN:
        case SDL_EVENT_MOUSE_BUTTON_UP:
            recorder_event(2,e->button.button*(e->button.down?1:-1),
                           int(e->button.x),int(e->button.y),guiCurrentScreen);
            break;
        case SDL_EVENT_MOUSE_MOTION:
            recorder_event(3,int(e->motion.x),int(e->motion.y),0,guiCurrentScreen);
            break;
        case SDL_EVENT_MOUSE_WHEEL:
            recorder_event(4,int(e->wheel.x),int(e->wheel.y),0,guiCurrentScreen);
            break;
        }
        return true;
    }
    return false;
}
