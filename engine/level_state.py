from dataclasses import dataclass, field


def _coord_key(x: float, y: float) -> str:
    return f"{round(float(x), 2)}:{round(float(y), 2)}"


def opponent_state_key(opp: dict) -> str:
    if opp.get("spawn_key"):
        return opp["spawn_key"]
    opp_type = opp.get("type") or opp.get("sprite") or opp.get("name", "enemy")
    return f"{opp_type}@{round(float(opp['x']), 2)}:{round(float(opp['y']), 2)}"


def chest_state_key(chest: dict) -> str:
    return f"chest@{_coord_key(chest['x'], chest['y'])}"


@dataclass
class LevelRecord:
    """In-memory runtime state for a single dungeon level."""

    opponents: dict[str, dict] = field(default_factory=dict)
    chests: dict[str, dict] = field(default_factory=dict)
    visited: bool = False

    def to_dict(self) -> dict:
        return {
            "visited": self.visited,
            "opponents": {k: dict(v) for k, v in self.opponents.items()},
            "chests": {k: dict(v) for k, v in self.chests.items()},
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "LevelRecord":
        if not data:
            return cls()
        return cls(
            visited=bool(data.get("visited", False)),
            opponents={k: dict(v) for k, v in (data.get("opponents") or {}).items()},
            chests={k: dict(v) for k, v in (data.get("chests") or {}).items()},
        )


@dataclass
class LevelStateTracker:
    """Tracks mutable per-level entity states across level transitions."""

    levels: dict[int, LevelRecord] = field(default_factory=dict)

    def get_record(self, level_id: int) -> LevelRecord:
        return self.levels.setdefault(int(level_id), LevelRecord())

    def sync_opponents(self, level_id: int, opponents: list[dict]) -> None:
        """Applies saved defeat/HP state to freshly expanded opponents, or seeds it."""
        record = self.get_record(level_id)
        record.visited = True

        for opp in opponents:
            key = opponent_state_key(opp)
            saved = record.opponents.get(key)
            if saved is not None:
                opp["alive"] = bool(saved.get("alive", True))
                if "hp" in saved:
                    opp["hp"] = saved["hp"]
                if not opp["alive"] and "x" in saved and "y" in saved:
                    opp["x"] = saved["x"]
                    opp["y"] = saved["y"]
            else:
                record.opponents[key] = {
                    "alive": bool(opp.get("alive", True)),
                    "hp": opp.get("hp", opp.get("max_hp", 1)),
                    "x": opp["x"],
                    "y": opp["y"],
                }

    def record_opponent(self, level_id: int, opp: dict) -> None:
        record = self.get_record(level_id)
        key = opponent_state_key(opp)
        record.opponents[key] = {
            "alive": bool(opp.get("alive", True)),
            "hp": opp.get("hp", 0),
            "x": opp["x"],
            "y": opp["y"],
        }

    def sync_chests(self, level_id: int, chests: list[dict]) -> None:
        """Applies saved chest open/loot state to freshly expanded chests, or seeds it."""
        record = self.get_record(level_id)
        record.visited = True

        for chest in chests:
            key = chest_state_key(chest)
            saved = record.chests.get(key)
            if saved is not None:
                chest["open"] = bool(saved.get("open", False))
                if "gold" in saved:
                    chest["gold"] = saved["gold"]
                saved_items = saved.get("items")
                if saved_items:
                    chest["items"] = [dict(it) for it in saved_items]
                elif chest["open"]:
                    chest["items"] = []
            else:
                record.chests[key] = {
                    "open": bool(chest.get("open", False)),
                    "gold": chest.get("gold", 0),
                    "items": [dict(it) for it in chest.get("items", [])],
                }

    def record_chest(self, level_id: int, chest: dict) -> None:
        record = self.get_record(level_id)
        key = chest_state_key(chest)
        record.chests[key] = {
            "open": bool(chest.get("open", False)),
            "gold": chest.get("gold", 0),
            "items": [dict(it) for it in chest.get("items", [])],
        }

    def to_save_dict(self) -> dict[str, dict]:
        return {
            str(level_id): rec.to_dict()
            for level_id, rec in sorted(self.levels.items())
        }

    def from_save_dict(self, data: dict | None, item_hydrator=None) -> None:
        self.levels.clear()
        if not data:
            return
        for raw_id, rec_data in data.items():
            try:
                level_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            rec = LevelRecord.from_dict(rec_data)
            if callable(item_hydrator):
                for chest_rec in rec.chests.values():
                    if isinstance(chest_rec, dict) and isinstance(chest_rec.get("items"), list):
                        chest_rec["items"] = [
                            hydrated
                            for it in chest_rec["items"]
                            if (hydrated := item_hydrator(it)) is not None
                        ]
            self.levels[level_id] = rec
