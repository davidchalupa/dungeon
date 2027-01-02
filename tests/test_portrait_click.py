"""Regression test: clicking a party member's portrait must select that member, in the normal window and in
fullscreen mode (F11 changes the window size).

Run from the repository root:
    python tests/test_portrait_click.py          # prints PASS or FAIL plus the clicks that failed
    python -m pytest tests/test_portrait_click.py
Exit codes of the script: 0 = pass, 1 = clicks select the wrong portrait, 2 = the test itself could not run."""
import contextlib
import io
import os
import subprocess
import sys
import traceback
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

FULLSCREEN_SIZES = [(1920, 1080), (2560, 1440), (1366, 768), (1280, 1024)]


class SetupError(Exception):
    pass


def run_scenarios():
    """Returns (number of clicks checked, list of failure descriptions)."""
    previous_cwd = os.getcwd()
    os.chdir(ROOT)  # the game loads its images relative to the repository root
    try:
        return _run_scenarios()
    finally:
        os.chdir(previous_cwd)


def _run_scenarios():
    quiet = io.StringIO()  # the game prints while loading assets; keep the output readable
    try:
        import pygame
        with contextlib.redirect_stdout(quiet):
            import dungeon
            import ui.common as common
    except BaseException:
        raise SetupError("import failed:\n" + traceback.format_exc()[-1500:])

    for name in ("handle_mouse_click", "check_party_portrait_click", "get_viewport_rect",
                 "display", "VIRTUAL_WIDTH", "VIRTUAL_HEIGHT"):
        if not hasattr(dungeon, name):
            raise SetupError(f"dungeon.{name} not found; adapt this test to the current code")

    seen = []
    original_lookup = dungeon.check_party_portrait_click

    def spy(*args, **kwargs):
        result = original_lookup(*args, **kwargs)
        seen.append(result)
        return result

    dungeon.check_party_portrait_click = spy
    try:
        rects = list(common.global_party_portrait_rects)
        if not rects:
            try:
                from ui import hud
                with contextlib.redirect_stdout(quiet):
                    hud.party_ui.draw_party_ui(dungeon.display.game_surface)
            except BaseException:
                raise SetupError("could not draw the party UI to get portrait rects:\n"
                                 + traceback.format_exc()[-1200:])
            rects = list(common.global_party_portrait_rects)
        if not rects:
            raise SetupError("no party portrait rects available")

        init = (getattr(dungeon, "INIT_WIDTH", 0), getattr(dungeon, "INIT_HEIGHT", 0))
        if min(init) < 400:
            init = (1000, 800)
        sizes = list(FULLSCREEN_SIZES)
        desktop = (getattr(dungeon, "DESKTOP_WIDTH", 0), getattr(dungeon, "DESKTOP_HEIGHT", 0))
        if min(desktop) >= 640 and desktop not in sizes:
            sizes.append(desktop)
        scenarios = [("windowed", init)] + [("fullscreen", s) for s in sizes]

        failures, checked = [], 0
        for mode, (w, h) in scenarios:
            try:
                dungeon.display.window = pygame.display.set_mode((w, h))
                dungeon.display.is_fullscreen = (mode == "fullscreen")
            except BaseException:
                raise SetupError(f"could not set up a {w}x{h} display:\n" + traceback.format_exc()[-1200:])
            vp = dungeon.get_viewport_rect(w, h)  # where the game draws its content in this window
            for i, rect in enumerate(rects):
                wx = int(round(vp.x + rect.centerx * vp.width / dungeon.VIRTUAL_WIDTH))
                wy = int(round(vp.y + rect.centery * vp.height / dungeon.VIRTUAL_HEIGHT))
                seen.clear()
                raised = None
                try:
                    with contextlib.redirect_stdout(quiet):
                        dungeon.handle_mouse_click(
                            SimpleNamespace(pos=(wx, wy), button=1, type=pygame.MOUSEBUTTONDOWN))
                except Exception as e:  # later parts of the handler may need game state; only the lookup matters
                    raised = f"{type(e).__name__}: {str(e)[:120]}"
                checked += 1
                if seen and seen[-1] == i:
                    continue
                if seen:
                    detail = f"selected {seen[-1]}, expected {i}"
                elif raised:
                    detail = f"no portrait lookup happened (the click handler raised {raised})"
                else:
                    detail = "no portrait lookup happened (the click handler returned before it)"
                failures.append(f"  {mode} {w}x{h}: click on portrait {i} at {(wx, wy)} -> {detail}")
        return checked, failures
    finally:
        dungeon.check_party_portrait_click = original_lookup


def test_clicking_a_portrait_selects_that_party_member():
    checked, failures = run_scenarios()
    assert not failures, "\n".join(failures[:12])


def _reexec_with_check_python_if_needed():
    """Evaluation scaffolding: if this Python has no pygame, rerun the script with the interpreter named by
    EVAL_CHECK_PYTHON (a separate venv that holds pygame)."""
    try:
        import pygame  # noqa: F401
        return
    except ImportError:
        pass
    alt = os.environ.get("EVAL_CHECK_PYTHON")
    if alt and not os.environ.get("_PORTRAIT_TEST_REEXEC"):
        env = dict(os.environ, _PORTRAIT_TEST_REEXEC="1")
        sys.exit(subprocess.call([alt, os.path.abspath(__file__)], env=env, cwd=ROOT))
    print("CHECK_ERROR: pygame is not installed for this Python")
    sys.exit(2)


def _main():
    _reexec_with_check_python_if_needed()
    try:
        checked, failures = run_scenarios()
    except SetupError as e:
        print("CHECK_ERROR: " + str(e))
        return 2
    except BaseException:
        print("CHECK_ERROR: unexpected error:\n" + traceback.format_exc()[-1500:])
        return 2
    if failures:
        print(f"FAIL: {len(failures)} of {checked} clicks did not select the clicked portrait")
        print("\n".join(failures[:12]))
        return 1
    print(f"PASS: {checked} clicks selected the right portrait")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
