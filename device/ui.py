"""Drawing helpers and touch hit-testing."""
from picovector import PicoVector, Polygon, ANTIALIAS_FAST

W = H = 480
BG = (0, 0, 0)
PANEL = (22, 24, 30)
BUTTON = (44, 48, 60)
WHITE = (255, 255, 255)
SOFT = (190, 195, 205)
ACCENT = (255, 196, 40)


class Canvas:
    def __init__(self, presto):
        self.presto = presto
        self.display = presto.display
        self.vector = PicoVector(self.display)
        self.vector.set_antialiasing(ANTIALIAS_FAST)
        self.vector.set_font("Roboto-Medium.af", 20)
        self.vector.set_font_word_spacing(100)
        self.vector.set_font_letter_spacing(100)
        self.pens = {}
        self.targets = []

    def pen(self, color):
        if color not in self.pens:
            self.pens[color] = self.display.create_pen(*color)
        self.display.set_pen(self.pens[color])

    def clear(self):
        self.targets = []
        self.pen(BG)
        self.display.clear()

    def box(self, x, y, w, h, color=PANEL, radius=0):
        self.pen(color)
        if not radius:
            self.display.rectangle(x, y, w, h)
            return
        shape = Polygon()
        shape.rectangle(x, y, w, h, corners=(radius,) * 4)
        self.vector.draw(shape)

    def width(self, text, size):
        self.vector.set_font_size(size)
        return self.vector.measure_text(text)[2]

    def fit(self, text, size, width):
        """Shorten with an ellipsis until it fits."""
        if self.width(text, size) <= width:
            return text
        while text and self.width(text + "...", size) > width:
            text = text[:-1]
        return text.rstrip() + "..."

    def text(self, text, x, y, size, color=WHITE, width=W, align="left"):
        """y is the text baseline; x is the left, centre or right edge."""
        if text == "":
            return
        text = self.fit(str(text), size, width)
        if align != "left":
            self.vector.set_font_size(size)
            left, _, used, _ = self.vector.measure_text(text)  # the ink starts `left` in from x
            x -= left + (used / 2 if align == "center" else used)
        self.pen(color)
        self.vector.set_font_size(size)
        self.vector.text(text, int(x), int(y))

    def degrees(self, value, x, y, size, color):
        """A number followed by a drawn degree sign (the font has none)."""
        self.text(value, x, y, size, color)
        r = max(3, size // 12)
        cx = x + self.width(str(value), size) + r + max(3, size // 16)
        cy = y - size * 7 // 10 + r
        ring = Polygon()
        ring.circle(cx, cy, r, stroke=max(2, r // 2))
        self.pen(color)
        self.vector.draw(ring)
        return cx + r - x

    def target(self, x, y, w, h, action):
        self.targets.append((x, y, w, h, action))

    def hit(self, px, py):
        for x, y, w, h, action in reversed(self.targets):
            if x <= px < x + w and y <= py < y + h:
                return action
        return None

    def button(self, x, y, w, h, action, label="", icon="", size=26, color=BUTTON, ink=WHITE):
        self.box(x, y, w, h, color, 10)
        if icon:
            self.icon(icon, x + w // 2, y + h // 2, ink)
        if label:
            self.text(label, x + w // 2, y + h // 2 + size // 3, size, ink, w - 16, "center")
        self.target(x, y, w, h, action)

    def icon(self, name, cx, cy, color=WHITE):
        self.pen(color)
        d = self.display
        if name == "play":
            d.triangle(cx - 9, cy - 14, cx - 9, cy + 14, cx + 15, cy)
        elif name == "pause":
            d.rectangle(cx - 11, cy - 13, 8, 27)
            d.rectangle(cx + 4, cy - 13, 8, 27)
        elif name == "next":
            d.triangle(cx - 14, cy - 12, cx - 14, cy + 12, cx + 6, cy)
            d.rectangle(cx + 8, cy - 12, 6, 25)
        elif name == "prev":
            d.triangle(cx + 14, cy - 12, cx + 14, cy + 12, cx - 6, cy)
            d.rectangle(cx - 13, cy - 12, 6, 25)
        elif name in ("louder", "quieter"):
            d.rectangle(cx - 12, cy - 2, 25, 5)
            if name == "louder":
                d.rectangle(cx - 2, cy - 12, 5, 25)
