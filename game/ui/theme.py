"""Shared look: charcoal, white, orange, subtle cyan."""
from ursina import Button, Entity, Text, color


def rgb(r, g, b, a=255):
    return color.Color(r / 255, g / 255, b / 255, a / 255)


CHARCOAL = rgb(16, 19, 25, 225)
PANEL = rgb(31, 37, 47, 242)
HOVER = rgb(52, 61, 76, 250)
WHITE = rgb(243, 245, 248)
MUTED = rgb(151, 164, 182)
ORANGE = rgb(251, 146, 60)
CYAN = rgb(34, 211, 238)


def panel(parent, pos, size, col=CHARCOAL, z=0):
    return Entity(parent=parent, model="quad", color=col, position=(pos[0], pos[1], z), scale=size)


def text(parent, txt, pos, size=1.0, col=WHITE, origin=(0, 0), wrap=None):
    t = Text(parent=parent, text=txt, position=(pos[0], pos[1], -.02), scale=size, color=col, origin=origin)
    if wrap:
        t.wordwrap = wrap
    return t


def button(parent, txt, pos, on_click, size=(.34, .052), col=PANEL):
    b = Button(parent=parent, text=txt, position=(pos[0], pos[1], -.01), scale=size, radius=.12,
               color=col, highlight_color=HOVER, pressed_color=ORANGE, text_color=WHITE, text_size=.8)
    b.on_click = on_click
    return b
