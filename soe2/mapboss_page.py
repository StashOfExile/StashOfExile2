"""3.3.0 owner: Map Boss (BETA) - its switch, status line, Test, and its Read Key job (mapboss.py)."""
from . import buglog
from . import mapboss as MB
from .config import SETTINGS, save_json

SAMPLE_AREA = "MapSump"               # Test: the card as it shows in Sump


class MapBossPage:
    def mb_on(self):
        from . import features as FEAT
        return bool(MB.cfg().get("on")) and FEAT.on("overlay")

    def mb_set(self, on):
        MB.cfg()["on"] = bool(on)
        save_json("settings.json", SETTINGS)
        if on and getattr(self, "br_reader", None) is None:          # (the game's log says which map you're in)
            try:
                self.breach_start()
            except Exception:
                buglog.caught()

    def mb_status(self):
        from .config import SETTINGS
        return f"On - press {SETTINGS.get('mapboss_key') or 'its key'} in a map, or on a map on the Atlas."

    def mb_area(self, kind, where):
        """(the game's log) Each area you enter: in a map, its id is kept for the Read Key."""
        self.mb_area_id = where[0] if kind == "map" and where else None

    def mapboss_look_job(self, ctx):
        """A press in a map with a boss on the list -> its card (the map from the game's log: nothing read from the
        picture). On the Atlas - your hideout or a town, a map hovered - its tooltip round the mouse is read for the
        map's name: the Atlas map check."""
        if not self.mb_on():
            return None
        if ctx.get("area") == "map":
            got = MB.card_for(getattr(self, "mb_area_id", None))
            if not got:
                return None

            def work():
                return got
        elif ctx.get("area") in ("hideout", "town") and ctx.get("ptr") is not None:
            from . import remnant as RM
            if getattr(self, "mb_ocr", None) is None:
                try:
                    self.mb_ocr = RM.ocr_available() == ""
                except Exception:
                    self.mb_ocr = False
            if not self.mb_ocr:
                return None
            g, ptr = ctx["g"], ctx["ptr"]

            def work():
                from . import screenread as SR, hover_page as HP, bosses as BS
                gx, gy, gw, gh = g
                pic = SR.capture((gx, gy, gx + gw, gy + gh), MB.NAME)
                if pic is None:
                    return None
                box = HP.region(ptr, g)
                if box[2] <= box[0] or box[3] <= box[1]:
                    return None
                cut = pic.crop((box[0] - gx, box[1] - gy, box[2] - gx, box[3] - gy))
                try:
                    lines = HP.read_lines(cut, gh, RM.ocr, want=lambda ls: any(BS.match_map(x) for x in ls))
                except Exception:
                    lines = []
                return MB.card_for_name(next((BS.match_map(x) for x in lines if BS.match_map(x)), None))
        else:
            return None

        def found(res):
            return bool(res)
        work.found = found

        def done(res):
            if res:
                self.mb_card(*res)
        return (MB.NAME, work, done)

    def ev_mapboss_key(self):
        """(window thread) Map Boss's own key: in a map, its boss card; anywhere else, nothing."""
        if self.look_area() == "map":
            got = MB.card_for(getattr(self, "mb_area_id", None))
            if got:
                self.mb_card(*got)
            else:
                from . import screenread as SR
                SR.nothing("Map Boss: no boss known for this map")
            return
        self.ev_look(only="Map Boss")                 # (hideout or town: the Atlas map under the mouse, one read)

    def mb_card(self, name, who, lines):
        from . import alertcard
        from .alerts_page import game_rect
        title = " and ".join(who)
        sub = name + ("\n" + "\n".join(lines) if lines else "")
        return alertcard.show(self.root, title, sub, color="#e0574a", mark="☠", secs=12, game=game_rect(),
                              tag=MB.NAME, rank=4, elements=True)

    def mb_test(self):
        """Overlay › Helpers › Test: the card as it shows in Sump."""
        got = MB.card_for(SAMPLE_AREA)
        return self.mb_card(*got) if got else None
