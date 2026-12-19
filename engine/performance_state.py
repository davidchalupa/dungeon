from dataclasses import dataclass
import time


ENABLE_PERF_LOGGING = True
TOWN_KEYS = {"mossy_stone", "town_door", "town_gate"}


@dataclass
class PerfWindowState:
    last_log: float = 0.0
    frames: int = 0
    total_ms: float = 0.0
    cast_ms: float = 0.0
    wall_ms: float = 0.0
    sprite_ms: float = 0.0
    ui_ms: float = 0.0
    layers: int = 0
    town_layers: int = 0
    max_h: int = 0
    max_layers_col: int = 0

    def reset(self) -> None:
        self.frames = 0
        self.total_ms = 0.0
        self.cast_ms = 0.0
        self.wall_ms = 0.0
        self.sprite_ms = 0.0
        self.ui_ms = 0.0
        self.layers = 0
        self.town_layers = 0
        self.max_h = 0
        self.max_layers_col = 0

    def record_and_maybe_log(
        self,
        *,
        total_ms: float,
        cast_ms: float,
        wall_ms: float,
        sprite_ms: float,
        ui_ms: float,
        frame_layers: int,
        frame_town_layers: int,
        frame_max_h: int,
        frame_max_layers_col: int,
        log_interval_s: float = 0.5,
        spike_threshold_ms: float = 33.3,
    ) -> None:
        self.frames += 1
        self.total_ms += total_ms
        self.cast_ms += cast_ms
        self.wall_ms += wall_ms
        self.sprite_ms += sprite_ms
        self.ui_ms += ui_ms
        self.layers += frame_layers
        self.town_layers += frame_town_layers
        self.max_h = max(self.max_h, frame_max_h)
        self.max_layers_col = max(self.max_layers_col, frame_max_layers_col)

        now = time.monotonic()
        spike = total_ms > spike_threshold_ms
        if spike or (now - self.last_log) >= log_interval_s:
            n = max(1, self.frames)
            tag = "SPIKE" if spike else "AVG"
            print(
                f"[render_game {tag}] total={self.total_ms / n:.1f}ms "
                f"(cast={self.cast_ms / n:.1f}, wall={self.wall_ms / n:.1f}, "
                f"spr={self.sprite_ms / n:.1f}, ui={self.ui_ms / n:.1f}) "
                f"layers={self.layers / n:.1f} town={self.town_layers / n:.1f} "
                f"max_col={self.max_layers_col} max_h={self.max_h}"
            )
            self.last_log = now
            self.reset()
