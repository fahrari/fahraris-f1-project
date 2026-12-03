"""F1 car runner game for the download wait screen."""
import random
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt, QTimer, QRect
from PyQt6.QtGui import QPainter, QColor, QFont, QPen, QBrush


# Car dimensions (side view, facing right)
CAR_W = 46
CAR_H = 14   # body height
CAR_HITBOX_H = 20  # includes wheels


class DinoCanvas(QWidget):
    GRAVITY = 0.9
    JUMP_VEL = -15
    GROUND_Y = 115   # y of ground line
    SPEED = 5
    FPS = 60
    CAR_X = 32       # fixed x of car left edge

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(145)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._reset()
        self._timer = QTimer(self)
        self._timer.setInterval(1000 // self.FPS)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _reset(self):
        self._car_y = self.GROUND_Y   # bottom of car
        self._vel_y = 0.0
        self._on_ground = True
        self._obstacles = []
        self._next_obs = random.randint(70, 130)
        self._frame = 0
        self._score = 0
        self._dead = False
        self._speed = self.SPEED

    def _jump(self):
        if self._dead:
            self._reset()
            return
        if self._on_ground:
            self._vel_y = self.JUMP_VEL
            self._on_ground = False

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Up, Qt.Key.Key_W):
            self._jump()

    def mousePressEvent(self, e):
        self._jump()

    def _tick(self):
        if self._dead:
            self.update()
            return

        self._frame += 1
        self._score += 1
        self._speed = self.SPEED + self._score / 600

        # Physics
        self._vel_y += self.GRAVITY
        self._car_y += self._vel_y
        if self._car_y >= self.GROUND_Y:
            self._car_y = self.GROUND_Y
            self._vel_y = 0.0
            self._on_ground = True

        # Spawn obstacles (traffic cones)
        self._next_obs -= 1
        if self._next_obs <= 0:
            h = random.randint(20, 36)
            self._obstacles.append([self.width() + 10, h])
            self._next_obs = random.randint(50, 110)

        # Move obstacles
        for obs in self._obstacles:
            obs[0] -= self._speed
        self._obstacles = [o for o in self._obstacles if o[0] > -30]

        # Collision — hitbox follows actual car position
        car_top = int(self._car_y) - CAR_HITBOX_H
        car_rect = QRect(self.CAR_X + 4, car_top, CAR_W - 8, CAR_HITBOX_H)
        for ox, oh in self._obstacles:
            obs_rect = QRect(int(ox), self.GROUND_Y - oh, 18, oh)
            if car_rect.intersects(obs_rect):
                self._dead = True

        self.update()

    def _draw_f1_car(self, p: QPainter, dy: int, dead: bool):
        """Draw a side-view F1 car with bottom at dy."""
        dx = self.CAR_X
        white  = QColor("#ffffff") if not dead else QColor("#E8002D")
        red    = QColor("#E8002D") if not dead else QColor("#aa0020")
        dark   = QColor("#111111")

        p.setPen(Qt.PenStyle.NoPen)

        # Rear wing (left side) — tall vertical + horizontal top
        p.setBrush(QBrush(red))
        p.drawRect(dx + 2, dy - CAR_H - 14, 3, 14)   # vertical strut
        p.drawRect(dx - 2, dy - CAR_H - 14, 11, 3)   # horizontal blade

        # Main body — low flat
        p.setBrush(QBrush(white))
        p.drawRect(dx, dy - CAR_H, CAR_W, CAR_H - 4)

        # Cockpit bump
        p.setBrush(QBrush(white))
        p.drawRect(dx + 14, dy - CAR_H - 10, 14, 10)

        # Cockpit opening (dark)
        p.setBrush(QBrush(dark))
        p.drawRect(dx + 16, dy - CAR_H - 8, 10, 7)

        # Red livery stripe on body
        p.setBrush(QBrush(red))
        p.drawRect(dx + 8, dy - CAR_H, CAR_W - 16, 4)

        # Front wing — thin bar at front bottom
        p.setBrush(QBrush(red))
        p.drawRect(dx + CAR_W - 2, dy - 6, 10, 3)   # endplate
        p.drawRect(dx + CAR_W - 10, dy - 4, 12, 2)  # blade

        # Wheels (circles) — rear and front
        wheel_r = 7
        p.setBrush(QBrush(dark))
        p.setPen(QPen(QColor("#444"), 1))
        # Rear wheel
        p.drawEllipse(dx + 4, dy - wheel_r * 2 + 2, wheel_r * 2, wheel_r * 2)
        # Front wheel
        p.drawEllipse(dx + CAR_W - 10, dy - wheel_r * 2 + 2, wheel_r * 2, wheel_r * 2)
        # Wheel highlight
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor("#333")))
        p.drawEllipse(dx + 7, dy - wheel_r * 2 + 5, wheel_r, wheel_r)
        p.drawEllipse(dx + CAR_W - 7, dy - wheel_r * 2 + 5, wheel_r, wheel_r)

    def _draw_cone(self, p: QPainter, cx: int, ch: int):
        """Draw a traffic cone obstacle."""
        base_w = 18
        p.setPen(Qt.PenStyle.NoPen)
        # Alternating orange/white stripes via triangles approximated as rects
        p.setBrush(QBrush(QColor("#FF6B00")))
        # Main cone body (trapezoid approximated)
        points_x = [cx + base_w // 2, cx, cx + base_w]
        top_y = self.GROUND_Y - ch
        p.drawRect(cx + 2, top_y, base_w - 4, ch // 2)
        p.drawRect(cx, top_y + ch // 2, base_w, ch // 2)
        # White stripe
        p.setBrush(QBrush(QColor("#ffffff")))
        p.drawRect(cx + 1, top_y + ch // 3, base_w - 2, 3)
        # Base
        p.setBrush(QBrush(QColor("#FF6B00")))
        p.drawRect(cx - 2, self.GROUND_Y - 5, base_w + 4, 5)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()

        # Ground
        p.setPen(QPen(QColor("#333"), 2))
        p.drawLine(0, self.GROUND_Y + 1, w, self.GROUND_Y + 1)
        # Track markings
        p.setPen(QPen(QColor("#222"), 1))
        for i in range(0, w, 40):
            offset = (self._frame * int(self._speed)) % 40
            p.drawLine(i - offset, self.GROUND_Y + 8, i - offset + 20, self.GROUND_Y + 8)

        # Score
        p.setFont(QFont("Coolvetica", 11))
        p.setPen(QColor("#555"))
        p.drawText(w - 90, 20, f"LAP  {self._score:05d}")

        # F1 car
        self._draw_f1_car(p, int(self._car_y), self._dead)

        # Obstacles
        p.setPen(Qt.PenStyle.NoPen)
        for ox, oh in self._obstacles:
            self._draw_cone(p, int(ox), oh)

        # Dead overlay
        if self._dead:
            p.setFont(QFont("Edge Racer", 12))
            p.setPen(QColor("#E8002D"))
            p.drawText(QRect(0, 35, w, 30), Qt.AlignmentFlag.AlignCenter, "RETIREMENT  —  PRESS SPACE")

        p.end()


class DinoGame(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(4)

        sorry = QLabel("Sorry for the wait — here's a game while you wait.")
        sorry.setObjectName("muted")
        sorry.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(sorry)

        hint = QLabel("Space / click to jump")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet("color: #333; font-size: 10px;")
        layout.addWidget(hint)

        self.canvas = DinoCanvas()
        layout.addWidget(self.canvas)
