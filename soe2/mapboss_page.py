"""3.3.0 owner: Map Boss (BETA) - its switch, status line, Test, and its Read Key job (mapboss.py).
3.4.1 owner, decision d15: Map Boss is on the Read Key like every other helper - its own key (r72) is gone."""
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
        return self.look_status(f"On - press {self.look_key_text()} in a map, or on a map on the Atlas.")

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
            work.reads_nothing = True                # (look_page.ev_look: no picture is taken for this alone)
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
                box = HP.region(ptr, g, HP.ATLAS_AROUND)
                box = (box[0], max(box[1], gy + int(gh * 0.09)), box[2], box[3])   # r155: not the act tabs
                if box[2] <= box[0] or box[3] <= box[1]:
                    return None
                cut = pic.crop((box[0] - gx, box[1] - gy, box[2] - gx, box[3] - gy))
                # 3.4.1 owner: in your hideout or a town it reads only a tooltip under the mouse - no tooltip frame
                # found, nothing is read (no text reading of the whole part round the mouse)
                from .core import tip_gate
                tip = tip_gate.tooltip(cut, gh, MB.NAME)
                if not tip:
                    return None
                name, read, band_read = None, [], None
                for box in (tip, MB.title_box(tip, gh)):    # r152: then with the title band above the frame found
                    try:
                        pic = cut.crop(box)
                        read = RM.ocr(pic)
                        name = MB.name_from_tooltip([t for t, _b in read])
                    except Exception:
                        name, read = None, []
                    if name:
                        break
                    band = MB.gold_band(pic, read)       # a corrupted map's gold-on-red title
                    if band is not None:
                        try:
                            band_read = [t for t, _b in RM.ocr(band)]
                            name = MB.name_from_tooltip(band_read + ["Biome"])
                        except Exception as e:
                            band_read, name = [f"error {e.__class__.__name__}"], None
                    if name:
                        break
                if not name:                             # r155: the flavor line names it
                    name = MB.name_from_flavour([t for t, _b in read])
                if not name:
                    SR._log(MB.miss_line(read, band_read))  # r153: what Windows' reader saw, for the next round
                return MB.card_for_name(name, any_map=ctx.get("area") != "map")
        else:
            return None

        def found(res):
            return bool(res)
        work.found = found
        if ctx.get("area") != "map":
            work.outranks = ("Map profit",)              # owner, 6 Dec: a map named on the Atlas: no Map Profit read

        def done(res):
            if res:
                self.mb_card(*res)
        return (MB.NAME, work, done)

    def mb_card(self, name, who, lines):
        from . import alertcard
        from .alerts_page import game_rect
        if not who:                                      # r156: a map with no boss of ours - its name and ranks
            title, sub = name, "\n".join(lines)
        elif len(who) > 1:                               # 6 Dec r150: each boss heads its own lines - no names twice
            title, sub = name, "\n".join(lines) if lines else "\n".join(who)
        else:
            title, sub = who[0], name + ("\n" + "\n".join(lines) if lines else "")
        return alertcard.show(self.root, title, sub, color="#e0574a", mark="☠" if who else "◆", secs=12, game=game_rect(),
                              tag=MB.NAME, rank=4, elements=True)

    def mb_test(self):
        """Settings › Overlay › Test a helper: the card as it shows in Sump."""
        got = MB.card_for(SAMPLE_AREA)
        return self.mb_card(*got) if got else None
