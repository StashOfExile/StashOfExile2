from . import Module


class MoneyMakers(Module):
    key, title, short, icon, kind = "money", "Farming Strategies", "Strats", "🪙", "module"
    beta = True                     # a beta page: its switch is in the Beta group of Settings › Features
    blurb = "Pick a way to farm, run it, see what it made."

    def build(self, body):
        self.app.build_money_window(body)

    def on_show(self):
        self.app.mm_on_show()
