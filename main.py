import sys, os, json, math, random, struct
from collections import deque

if sys.platform.startswith("linux"):
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QMessageBox, QColorDialog, QFileDialog
)
from PyQt6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QPixmap, QLinearGradient, QPainterPath, QAction, QActionGroup, QIcon
)
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF, QBuffer, QIODevice, QByteArray, QTranslator, QLocale
from PyQt6.QtMultimedia import QAudio, QAudioFormat, QAudioSink

THEMES = {
    "fairytale": [
        "🐺", "🐰", "🦊", "🐻", "🦔", "🐿️", "🦉", "🐉", "🦄", "🐸",
        "🐱", "🐶", "🐭", "🐗", "🦌", "🦡", "🦝", "🦢", "🐓", "🦆",
        "🐝", "🦋", "🐢", "👑", "🍄", "🌲", "🍎", "🍯", "🏰", "🪄",
        "🧚", "🧙", "🐻‍❄️", "🦅", "🕊️", "🐇", "🦁", "🐴", "🐐", "🐑",
    ],
    "crystals": [
        "💎", "🔮", "🍀", "🎯", "🎲", "🧩", "⚙️", "🔑", "🔔", "🎈",
        "🎭", "👑", "🚀", "⚓", "🛸", "🎵", "♠️", "♥️", "♦️", "♣️",
        "🧭", "🛡️", "🔥", "❄️", "⚡", "🌟", "🌙", "☀️", "🌀", "🏆",
        "🎁", "🎀", "🏮", "🎐", "🧿", "💠", "🔷", "🔶", "⭐", "✨",
    ],
    "neon": [
        "🛑", "🔶", "🔷", "🔸", "🔹", "🔺", "🔻", "🟢", "🔵", "🟣",
        "🟡", "🟠", "🟥", "🟪", "🟩", "🟨", "➕", "✖️", "❓", "❗",
        "🔱", "♾️", "🎶", "🏁", "🚩", "💠", "💫", "💥", "⚡", "🔥",
        "🌈", "❄️", "💎", "🔮", "🎯", "🪐", "☄️", "🛸", "🚀", "👾",
    ],
    "food": [
        "🍎", "🍌", "🍉", "🍇", "🍓", "🍒", "🍍", "🥝", "🍋", "🍊",
        "🥑", "🥕", "🌽", "🌶️", "🍄", "🥦", "🍕", "🍔", "🍟", "🍩",
        "🍿", "🍫", "🍬", "🍦", "🧁", "☕", "🍹", "🍙", "🍳", "🥞",
        "🍯", "🍪", "🥨", "🥐", "🧀", "🥩", "🍤", "🍣", "🍐", "🍑",
    ],
    "animals": [
        "🦊", "🐸", "🐼", "🐱", "🐶", "🐵", "🐰", "🐯", "🐷", "🐉",
        "🐢", "🦅", "🦉", "🦄", "🐝", "🦋", "🐙", "🦀", "🐬", "🦖",
        "🦕", "🦩", "🦔", "🐿️", "🦎", "🐍", "🦥", "🦦", "🦘", "🦡",
        "🦚", "🦜", "🦭", "🐳", "🦈", "🐘", "🦒", "🦓", "🦛", "🦏",
    ],
}

TILE_BG_PALETTE = [
    "#ffadad", "#ffd6a5", "#fdffb6", "#caffbf", "#9bf6ff",
    "#a0c4ff", "#bdb2ff", "#ffc6ff", "#f1c0e8", "#cfbaf0",
    "#a3c4f3", "#90dbf4", "#8eecf5", "#98f5e1", "#b9fbc0",
    "#fde4cf", "#ffcfd2", "#f4978e", "#f8ad9d", "#fbc4ab",
]

class SoundEngine:
    def __init__(self):
        self.sample_rate = 22050
        self.fmt = QAudioFormat()
        self.fmt.setSampleRate(self.sample_rate)
        self.fmt.setChannelCount(1)
        self.fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self.sfx_sinks = []
        self.music_sink = None
        self.music_buffer = None
        self.music_data = None
        self.music_enabled = True
        self.current_melody = "chill"

    def _synth(self, notes, dur, amp=0.22, square=False, decay=1.4):
        buf = bytearray()
        n_samp = int(self.sample_rate * dur)
        for freq in notes:
            for i in range(n_samp):
                t = i / self.sample_rate
                env = math.exp(-decay * (i / max(1, n_samp))) * min(1.0, i / 120.0)
                val = 0.0 if freq <= 0 else ((1.0 if math.sin(2.0 * math.pi * freq * t) >= 0 else -1.0) if square else math.sin(2.0 * math.pi * freq * t))
                buf.extend(struct.pack("<h", int(max(-1.0, min(1.0, val * amp * env)) * 32767)))
        return bytes(buf)

    def play_sfx(self, kind="click"):
        seqs = {"click": ([523.25], 0.06, 0.22, False), "match": ([523.25, 659.25, 783.99], 0.07, 0.25, False), "error": ([196.0, 164.81], 0.09, 0.22, True), "hint": ([659.25, 880.0], 0.08, 0.20, False), "shuffle": ([392.0, 493.88, 587.33, 783.99], 0.06, 0.22, False), "win": ([523.25, 659.25, 783.99, 1046.5], 0.12, 0.28, False)}
        notes, dur, amp, sq = seqs.get(kind, seqs["click"])
        ba = QByteArray(self._synth(notes, dur, amp, sq))
        qbuf = QBuffer(); qbuf.setData(ba); qbuf.open(QIODevice.OpenModeFlag.ReadOnly)
        sink = QAudioSink(self.fmt)
        self.sfx_sinks.append((sink, qbuf, ba))
        if len(self.sfx_sinks) > 8:
            os_, ob_, _ = self.sfx_sinks.pop(0); os_.stop(); ob_.close()
        sink.start(qbuf)

    def start_music(self, melody="chill"):
        self.current_melody = melody
        self.stop_music()
        if not self.music_enabled: return
        tracks = {"chill": ([261.63, 329.63, 392.0, 493.88, 392.0, 329.63, 293.66, 349.23, 440.0, 523.25, 440.0, 349.23], 0.34, False), "arcade": ([329.63, 392.0, 523.25, 392.0, 349.23, 440.0, 587.33, 440.0, 392.0, 493.88, 659.25, 493.88], 0.24, True), "zen": ([220.0, 261.63, 329.63, 392.0, 329.63, 261.63, 196.0, 246.94, 293.66, 392.0, 293.66, 246.94], 0.45, False)}
        notes, dur, sq = tracks.get(melody, tracks["chill"])
        self.music_data = QByteArray(self._synth(notes, dur, 0.08, sq, decay=0.9))
        self.music_buffer = QBuffer(); self.music_buffer.setData(self.music_data); self.music_buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.music_sink = QAudioSink(self.fmt)
        def _on_state(st):
            if st == QAudio.State.IdleState and self.music_enabled and self.music_sink:
                self.music_sink.stop(); self.music_buffer.seek(0); self.music_sink.start(self.music_buffer)
        self.music_sink.stateChanged.connect(_on_state)
        self.music_sink.start(self.music_buffer)

    def pause_music(self):
        if self.music_sink: self.music_sink.suspend()

    def resume_music(self):
        if self.music_sink and self.music_enabled: self.music_sink.resume()

    def stop_music(self):
        if self.music_sink: self.music_sink.stop(); self.music_sink = None
        if self.music_buffer: self.music_buffer.close(); self.music_buffer = None

class BoardCanvas(QWidget):
    def __init__(self, game):
        super().__init__(game)
        self.game = game

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.game.render_canvas(p, self.width(), self.height())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            self.game.on_click(pos.x(), pos.y())
        elif event.button() == Qt.MouseButton.RightButton:
            self.game.show_hint()

class ZnaytyParuGame(QMainWindow):
    def get_base_dir(self):
        return os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))

    def get_resource_dir(self):
        return sys._MEIPASS if getattr(sys, "_MEIPASS", None) else self.get_base_dir()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Знайти пару — Класична кампанія")
        ico = os.path.join(self.get_resource_dir(), "znaytyparu_icon.png")
        if os.path.exists(ico):
            self.setWindowIcon(QIcon(ico))
        self.resize(1120, 680)
        self.setMinimumSize(820, 520)

        self.rows, self.cols = 8, 16
        self.margin_x, self.margin_y, self.timer_height = 28.0, 62.0, 22.0
        self.bg_color = "#131c31"
        self.mono_tile_color = "#f1f5f9"
        self.colored_tiles = True
        self.current_theme = "fairytale"
        self.difficulty = "normal"
        self.music_enabled = True
        self.current_melody = "chill"
        self.level = 1
        self.score = 0
        self.shuffles_left = 10
        self.max_time = 270
        self.time_left = 270.0
        self.speed_multiplier = 1.0
        self.is_paused = False
        self._auto_paused = False
        self.is_animating = False
        self.selected = None
        self.hint_pair = None
        self.hint_path = None
        self.hint_index = 0
        self.lightning_path = None
        self.undo_stack = []
        self.grid = [[""] * (self.cols + 2) for _ in range(self.rows + 2)]

        self.highscore_file = os.path.join(self.get_base_dir(), "znaytyparu_highscore.json")
        self.leaderboard = self.load_leaderboard()
        self.high_score = self.leaderboard[0]["score"] if self.leaderboard else 0

        self.audio = SoundEngine()
        self.canvas = BoardCanvas(self)
        self.setCentralWidget(self.canvas)
        self.setup_menu()

        self.game_timer = QTimer(self)
        self.game_timer.timeout.connect(self.update_timer)
        self.start_new_game()
        self.audio.start_music(self.current_melody)

    def auto_pause(self):
        if not self.is_paused and not self.is_animating:
            self._auto_paused = True
            self.is_paused = True
            self.stop_timer()
            self.audio.pause_music()
            self.canvas.update()

    def auto_resume(self):
        if self._auto_paused and self.is_paused:
            self._auto_paused = False
            self.is_paused = False
            if self.music_enabled:
                self.audio.resume_music()
            self.start_timer()
            self.canvas.update()

    def closeEvent(self, event):
        self.stop_timer()
        self.audio.stop_music()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.toggle_pause()
        elif event.key() in (Qt.Key.Key_F1, Qt.Key.Key_Space):
            self.show_hint()
        elif event.key() == Qt.Key.Key_F5:
            self.manual_shuffle()
        super().keyPressEvent(event)

    def setup_menu(self):
        self.setStyleSheet("""
            QMainWindow, QDialog, QMessageBox { background-color: #0f172a; color: #f8fafc; }
            QMessageBox QLabel { color: #f1f5f9; font-size: 14px; padding: 6px; }
            QPushButton { background-color: #0284c7; color: #fff; border: 1px solid #38bdf8; border-radius: 8px; padding: 7px 20px; font-weight: bold; }
            QPushButton:hover { background-color: #0369a1; }
            QMenuBar { background-color: #0b1120; color: #e2e8f0; border-bottom: 1px solid #1e293b; padding: 4px 10px; font-size: 13px; font-weight: 600; }
            QMenuBar::item { background: transparent; padding: 6px 14px; border-radius: 6px; }
            QMenuBar::item:selected { background-color: #1e293b; color: #38bdf8; }
            QMenu { background-color: #1e293b; color: #f8fafc; border: 1px solid #334155; border-radius: 10px; padding: 6px; font-size: 13px; }
            QMenu::item { padding: 7px 24px 7px 14px; border-radius: 6px; }
            QMenu::item:selected { background-color: #0284c7; color: #fff; }
        """)
        mb = self.menuBar()

        f_menu = mb.addMenu("Файл")
        f_menu.addAction("Нова гра", "Ctrl+N", self.start_new_game)
        f_menu.addAction("Зберегти гру...", "Ctrl+S", self.save_game)
        f_menu.addAction("Завантажити гру...", "Ctrl+O", self.load_game)
        f_menu.addSeparator()
        f_menu.addAction("Таблиця рекордів 🏆", self.show_leaderboard)
        f_menu.addSeparator()
        f_menu.addAction("Вихід", "Ctrl+Q", self.close)

        g_menu = mb.addMenu("Гра")
        g_menu.addAction("Підказка 💡 (F1)", self.show_hint)
        g_menu.addAction("Перемішати 🔀 (F5)", self.manual_shuffle)
        g_menu.addAction("Скасувати хід ↩️", "Ctrl+Z", self.undo_move)
        g_menu.addSeparator()
        g_menu.addAction("Пауза ⏸️ (Esc)", self.toggle_pause)
        g_menu.addAction("Почати рівень спочатку", self.restart_level)

        s_menu = mb.addMenu("Налаштування")
        t_sub = s_menu.addMenu("Тема плиток")
        t_grp = QActionGroup(self)
        for key, lbl in [
            ("fairytale", "🐺 Казкові герої (Головна)"),
            ("crystals", "💎 Кристали та Артефакти"),
            ("neon", "🛑 Неонові знаки"),
            ("food", "🍎 Фрукти та Смаколики"),
            ("animals", "🦊 Тварини світу"),
        ]:
            act = QAction(lbl, self, checkable=True)
            act.setChecked(key == self.current_theme)
            act.triggered.connect(lambda c, k=key: self.change_theme(k))
            t_grp.addAction(act)
            t_sub.addAction(act)

        d_sub = s_menu.addMenu("Складність")
        d_grp = QActionGroup(self)
        for key, lbl in [("training", "Тренування (без часу)"), ("easy", "Легка (330 с)"), ("normal", "Звичайна (270 с)"), ("hard", "Складна (210 с)")]:
            act = QAction(lbl, self, checkable=True)
            act.setChecked(key == self.difficulty)
            act.triggered.connect(lambda c, k=key: self.change_difficulty(k))
            d_grp.addAction(act)
            d_sub.addAction(act)

        m_sub = s_menu.addMenu("Мелодія фону")
        m_grp = QActionGroup(self)
        for key, lbl in [("chill", "Спокійна (Релакс)"), ("arcade", "Аркадна (Ретро)"), ("zen", "Медитативна (Дзен)")]:
            act = QAction(lbl, self, checkable=True)
            act.setChecked(key == self.current_melody)
            act.triggered.connect(lambda c, k=key: self.change_melody(k))
            m_grp.addAction(act)
            m_sub.addAction(act)

        act_mus = QAction("Фонова музика", self, checkable=True)
        act_mus.setChecked(True)
        act_mus.triggered.connect(self.toggle_music)
        s_menu.addAction(act_mus)

        act_col = QAction("Кольорові плитки", self, checkable=True)
        act_col.setChecked(True)
        act_col.triggered.connect(self.toggle_colored_tiles)
        s_menu.addAction(act_col)

        s_menu.addAction("Колір однотонних плиток...", self.pick_tile_color)
        s_menu.addAction("Колір фону...", self.pick_bg_color)

        lvl_sub = s_menu.addMenu("Перейти на рівень")
        for lv in range(1, 9):
            lvl_sub.addAction(f"Рівень {lv}", lambda c=False, l=lv: self.select_level(l))

        h_menu = mb.addMenu("Довідка")
        h_menu.addAction("Правила гри", self.show_rules)
        h_menu.addAction("Про програму", self.show_about)

    def toggle_colored_tiles(self, c):
        self.colored_tiles = c
        self.canvas.update()

    def pick_tile_color(self):
        col = QColorDialog.getColor(QColor(self.mono_tile_color), self, "Оберіть колір плиток")
        if col.isValid():
            self.mono_tile_color = col.name()
            self.colored_tiles = False
            self.canvas.update()

    def pick_bg_color(self):
        col = QColorDialog.getColor(QColor(self.bg_color), self, "Оберіть колір фону")
        if col.isValid():
            self.bg_color = col.name()
            self.canvas.update()

    def change_theme(self, key):
        old_vals = THEMES[self.current_theme]
        new_vals = THEMES[key]
        mapping = {old_vals[i]: new_vals[i] for i in range(min(len(old_vals), len(new_vals)))}
        self.current_theme = key
        for r in range(1, self.rows + 1):
            for c in range(1, self.cols + 1):
                if self.grid[r][c] in mapping:
                    self.grid[r][c] = mapping[self.grid[r][c]]
        self.canvas.update()

    def change_difficulty(self, key):
        self.difficulty = key
        self.max_time = {"training": 9999, "easy": 330, "normal": 270, "hard": 210}[key]
        self.start_new_game()

    def change_melody(self, key):
        self.current_melody = key
        self.audio.start_music(key)

    def toggle_music(self, c):
        self.music_enabled = c
        self.audio.music_enabled = c
        if c:
            self.audio.start_music(self.current_melody)
        else:
            self.audio.stop_music()

    def select_level(self, lvl):
        self.level = lvl
        self.restart_level()

    def toggle_pause(self):
        if self.is_animating:
            return
        self._auto_paused = False
        self.is_paused = not self.is_paused
        if self.is_paused:
            self.stop_timer()
            self.audio.pause_music()
        else:
            self.audio.resume_music()
            self.start_timer()
        self.canvas.update()

    def start_new_game(self):
        self.level = 1
        self.score = 0
        self.shuffles_left = 10
        self.speed_multiplier = 1.0
        self.restart_level()

    def start_timer(self):
        if self.difficulty != "training" and not self.is_paused:
            self.game_timer.start(100)

    def stop_timer(self):
        self.game_timer.stop()

    def update_timer(self):
        if self.difficulty == "training" or self.is_paused or self.is_animating:
            return
        self.time_left -= 0.1 * self.speed_multiplier
        if self.time_left <= 0:
            self.time_left = 0
            self.stop_timer()
            self.record_current_score()
            QMessageBox.critical(self, "Час вийшов", f"Час сплив!\nВаш рахунок: {self.score}")
            self.start_new_game()
            return
        self.canvas.update()

    def restart_level(self):
        self.is_paused = False
        self._auto_paused = False
        self.is_animating = False
        self.selected = None
        self.hint_pair = None
        self.hint_index = 0
        self.lightning_path = None
        self.undo_stack.clear()
        self.time_left = float(self.max_time)
        self.create_board()
        self.start_timer()
        self.canvas.update()

    def create_board(self):
        symbols = THEMES[self.current_theme][:32]
        pairs = (self.rows * self.cols) // 2
        pool = [symbols[i % len(symbols)] for i in range(pairs)] * 2
        for _ in range(30):
            random.shuffle(pool)
            idx = 0
            for r in range(1, self.rows + 1):
                for c in range(1, self.cols + 1):
                    self.grid[r][c] = pool[idx]
                    idx += 1
            if self.count_available_moves() >= 3:
                return

    def find_path(self, r1, c1, r2, c2):
        if (r1, c1) == (r2, c2) or self.grid[r1][c1] == "" or self.grid[r1][c1] != self.grid[r2][c2]:
            return None
        dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        q = deque()
        visited = {}
        for d, (dr, dc) in enumerate(dirs):
            nr, nc = r1 + dr, c1 + dc
            if 0 <= nr <= self.rows + 1 and 0 <= nc <= self.cols + 1:
                if (nr, nc) == (r2, c2) or self.grid[nr][nc] == "":
                    q.append((nr, nc, d, 0, [(r1, c1), (nr, nc)]))
                    visited[(nr, nc, d)] = 0
        while q:
            r, c, d, turns, path = q.popleft()
            if (r, c) == (r2, c2):
                return path
            for nd, (dr, dc) in enumerate(dirs):
                nt = turns + (0 if nd == d else 1)
                if nt > 2:
                    continue
                nr, nc = r + dr, c + dc
                if 0 <= nr <= self.rows + 1 and 0 <= nc <= self.cols + 1:
                    if (nr, nc) == (r2, c2) or self.grid[nr][nc] == "":
                        if visited.get((nr, nc, nd), 99) > nt:
                            visited[(nr, nc, nd)] = nt
                            q.append((nr, nc, nd, nt, path + [(nr, nc)]))
        return None

    def get_all_moves(self):
        tiles = [(r, c) for r in range(1, self.rows + 1) for c in range(1, self.cols + 1) if self.grid[r][c] != ""]
        moves = []
        for i in range(len(tiles)):
            for j in range(i + 1, len(tiles)):
                p = self.find_path(tiles[i][0], tiles[i][1], tiles[j][0], tiles[j][1])
                if p:
                    moves.append((tiles[i], tiles[j]))
        return moves

    def count_available_moves(self):
        return len(self.get_all_moves())

    def show_hint(self):
        if self.is_paused or self.is_animating:
            return
        moves = self.get_all_moves()
        if moves:
            pair = moves[self.hint_index % len(moves)]
            self.hint_pair = pair
            self.hint_path = self.find_path(pair[0][0], pair[0][1], pair[1][0], pair[1][1])
            self.hint_index += 1
            self.audio.play_sfx("hint")
            self.canvas.update()

    def manual_shuffle(self):
        if self.is_paused or self.is_animating:
            return
        if self.shuffles_left <= 0:
            QMessageBox.warning(self, "Перемішування", "Перемішувань більше не залишилось!")
            return
        if self.shuffle_remaining():
            self.shuffles_left -= 1
            self.audio.play_sfx("shuffle")
            self.canvas.update()

    def shuffle_remaining(self):
        coords = [(r, c) for r in range(1, self.rows + 1) for c in range(1, self.cols + 1) if self.grid[r][c] != ""]
        vals = [self.grid[r][c] for r, c in coords]
        if len(vals) < 2:
            return False
        for _ in range(40):
            random.shuffle(vals)
            for (r, c), v in zip(coords, vals):
                self.grid[r][c] = v
            if self.count_available_moves() > 0:
                self.selected = None
                self.hint_pair = None
                return True
        return False

    def undo_move(self):
        if self.is_paused or self.is_animating or not self.undo_stack:
            return
        self.grid, self.score = self.undo_stack.pop()
        self.selected = None
        self.hint_pair = None
        self.audio.play_sfx("click")
        self.canvas.update()

    def _tile_geom(self, w, h):
        avail_w = w - 2 * self.margin_x
        avail_h = h - self.margin_y - self.timer_height - 20.0
        tw = avail_w / self.cols
        th = avail_h / self.rows
        return tw, th

    def on_click(self, x, y):
        if self.is_paused:
            self.toggle_pause()
            return
        if self.is_animating:
            return
        tw, th = self._tile_geom(self.canvas.width(), self.canvas.height())
        c = int((x - self.margin_x) // tw) + 1
        r = int((y - self.margin_y) // th) + 1
        if not (1 <= r <= self.rows and 1 <= c <= self.cols) or self.grid[r][c] == "":
            return
        if self.selected is None:
            self.selected = (r, c)
            self.audio.play_sfx("click")
            self.canvas.update()
            return
        if self.selected == (r, c):
            self.selected = None
            self.audio.play_sfx("click")
            self.canvas.update()
            return
        r1, c1 = self.selected
        path = self.find_path(r1, c1, r, c)
        if path:
            self.undo_stack.append(([row[:] for row in self.grid], self.score))
            if len(self.undo_stack) > 15:
                self.undo_stack.pop(0)
            self.lightning_path = path
            self.selected = None
            self.hint_pair = None
            self.hint_path = None
            self.hint_index = 0
            self.is_animating = True
            self.audio.play_sfx("match")
            self.canvas.update()
            QTimer.singleShot(140, lambda: self._finish_match(r1, c1, r, c))
        else:
            self.selected = (r, c)
            self.audio.play_sfx("error")
            self.canvas.update()

    def _finish_match(self, r1, c1, r2, c2):
        self.grid[r1][c1] = ""
        self.grid[r2][c2] = ""
        self.lightning_path = None
        self.score += 10 * self.level
        if self.difficulty != "training":
            self.time_left = min(float(self.max_time), self.time_left + 1.5)
        if self.score > self.high_score:
            self.high_score = self.score
        self._apply_gravity()
        self.finalize_after_shift()

    def _apply_gravity(self):
        if self.level == 2:
            for r in range(1, self.rows + 1):
                vals = [self.grid[r][c] for c in range(1, self.cols + 1) if self.grid[r][c] != ""]
                vals = [""] * (self.cols - len(vals)) + vals
                for c in range(1, self.cols + 1):
                    self.grid[r][c] = vals[c - 1]
        elif self.level == 3:
            for r in range(1, self.rows + 1):
                vals = [self.grid[r][c] for c in range(1, self.cols + 1) if self.grid[r][c] != ""]
                vals = vals + [""] * (self.cols - len(vals))
                for c in range(1, self.cols + 1):
                    self.grid[r][c] = vals[c - 1]
        elif self.level == 4:
            for c in range(1, self.cols + 1):
                vals = [self.grid[r][c] for r in range(1, self.rows + 1) if self.grid[r][c] != ""]
                vals = vals + [""] * (self.rows - len(vals))
                for r in range(1, self.rows + 1):
                    self.grid[r][c] = vals[r - 1]
        elif self.level == 5:
            for c in range(1, self.cols + 1):
                vals = [self.grid[r][c] for r in range(1, self.rows + 1) if self.grid[r][c] != ""]
                vals = [""] * (self.rows - len(vals)) + vals
                for r in range(1, self.rows + 1):
                    self.grid[r][c] = vals[r - 1]
        elif self.level == 6:
            mid = self.cols // 2
            for r in range(1, self.rows + 1):
                left = [self.grid[r][c] for c in range(1, mid + 1) if self.grid[r][c] != ""]
                right = [self.grid[r][c] for c in range(mid + 1, self.cols + 1) if self.grid[r][c] != ""]
                row_vals = [""] * (mid - len(left)) + left + right + [""] * (mid - len(right))
                for c in range(1, self.cols + 1):
                    self.grid[r][c] = row_vals[c - 1]
        elif self.level == 7:
            mid = self.cols // 2
            for r in range(1, self.rows + 1):
                left = [self.grid[r][c] for c in range(1, mid + 1) if self.grid[r][c] != ""]
                right = [self.grid[r][c] for c in range(mid + 1, self.cols + 1) if self.grid[r][c] != ""]
                row_vals = left + [""] * (mid - len(left)) + [""] * (mid - len(right)) + right
                for c in range(1, self.cols + 1):
                    self.grid[r][c] = row_vals[c - 1]
        elif self.level == 8:
            mid_r = self.rows // 2
            for c in range(1, self.cols + 1):
                top = [self.grid[r][c] for r in range(1, mid_r + 1) if self.grid[r][c] != ""]
                bot = [self.grid[r][c] for r in range(mid_r + 1, self.rows + 1) if self.grid[r][c] != ""]
                col_vals = [""] * (mid_r - len(top)) + top + bot + [""] * (mid_r - len(bot))
                for r in range(1, self.rows + 1):
                    self.grid[r][c] = col_vals[r - 1]

    def finalize_after_shift(self):
        self.is_animating = False
        has_tiles = any(self.grid[r][c] != "" for r in range(1, self.rows + 1) for c in range(1, self.cols + 1))
        if has_tiles and self.count_available_moves() == 0:
            if self.shuffles_left > 0 and self.shuffle_remaining():
                self.shuffles_left -= 1
                QMessageBox.information(self, "Перемішування", f"Доступних ходів не залишилось! Автоматичне перемішування.\nЗалишилось спроб: {self.shuffles_left}/10")
            else:
                self.stop_timer()
                self.record_current_score()
                QMessageBox.critical(self, "Поразка", f"Більше немає ходів і перемішувань!\nРахунок: {self.score}")
                self.start_new_game()
                return
        self.canvas.update()
        self.check_win()

    def check_win(self):
        if any(self.grid[r][c] != "" for r in range(1, self.rows + 1) for c in range(1, self.cols + 1)):
            return
        self.stop_timer()
        self.audio.play_sfx("win")
        bonus = int(self.time_left) * 2 if self.difficulty != "training" else 100
        self.score += bonus
        if self.score > self.high_score:
            self.high_score = self.score
        msgs = {
            1: ("РІВЕНЬ 1 ПРОЙДЕНО!", "Починається рівень 2!\nПлитки зсуваються ВПРАВО.", 2),
            2: ("РІВЕНЬ 2 ПРОЙДЕНО!", "Починається рівень 3!\nПлитки зсуваються ВЛІВО.", 3),
            3: ("РІВЕНЬ 3 ПРОЙДЕНО!", "Починається рівень 4!\nПлитки зсуваються ВГОРУ.", 4),
            4: ("РІВЕНЬ 4 ПРОЙДЕНО!", "Починається рівень 5!\nПлитки зсуваються ВНИЗ.", 5),
            5: ("РІВЕНЬ 5 ПРОЙДЕНО!", "Починається рівень 6!\nПлитки зсуваються ДО ЦЕНТРУ по горизонталі.", 6),
            6: ("РІВЕНЬ 6 ПРОЙДЕНО!", "Починається рівень 7!\nПлитки розходяться ВІД ЦЕНТРУ до країв.", 7),
            7: ("РІВЕНЬ 7 ПРОЙДЕНО!", "Починається фінальний рівень 8!\nПлитки зсуваються ДО ЦЕНТРУ по вертикалі.", 8),
        }
        if self.level in msgs:
            title, text, next_lvl = msgs[self.level]
            self.shuffles_left = min(10, self.shuffles_left + 1)
            QMessageBox.information(self, title, f"{text}\n\nБонус часу: +{bonus}\n🎁 +1 перемішування (всього: {self.shuffles_left}/10)")
            self.level = next_lvl
            self.restart_level()
        else:
            self.record_current_score()
            self.shuffles_left = min(10, self.shuffles_left + 1)
            self.speed_multiplier = round(self.speed_multiplier + 0.15, 2)
            QMessageBox.information(self, "КАМПАНІЮ ПРОЙДЕНО! 🏆", f"Вітаємо! Усі 8 рівнів пройдено!\nРахунок: {self.score}\n\nПочинається нове коло ({self.speed_multiplier}x)!")
            self.level = 1
            self.restart_level()

    def render_canvas(self, p: QPainter, w: int, h: int):
        b = QColor(self.bg_color)
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0.0, b.darker(145))
        g.setColorAt(0.5, b)
        g.setColorAt(1.0, b.darker(165))
        p.fillRect(0, 0, w, h, QBrush(g))

        arena = QRectF(self.margin_x - 8, self.margin_y - 8, w - (self.margin_x - 8) * 2, h - self.margin_y - self.timer_height - 14)
        p.setPen(QPen(QColor(56, 189, 248, 55), 1.5))
        p.setBrush(QColor(8, 13, 24, 130))
        p.drawRoundedRect(arena, 14, 14)

        moves = self.count_available_moves()
        spd = f" · {self.speed_multiplier:.2f}x" if self.speed_multiplier > 1.0 else ""
        def pill(rf, brd, ts, col, fs=11):
            p.setPen(QPen(QColor(brd), 1.5))
            p.setBrush(QColor(15, 23, 42, 210))
            p.drawRoundedRect(rf, 10, 10)
            p.setPen(QColor(col))
            p.setFont(QFont("Ubuntu", fs, QFont.Weight.Bold))
            p.drawText(rf, Qt.AlignmentFlag.AlignCenter, ts)

        lw, mw, rw = min(285.0, (w - 60) * 0.30), min(350.0, (w - 60) * 0.36), min(260.0, (w - 60) * 0.28)
        pill(QRectF(22, 10, lw, 34), "#22c55e" if moves > 0 else "#ef4444", f"🎯 РІВЕНЬ {self.level}{spd}  |  ХОДИ: {moves}", "#4ade80" if moves > 0 else "#f87171")
        pill(QRectF((w - mw) / 2, 10, mw, 34), "#38bdf8", f"⭐ РАХУНОК: {self.score}  |  🏆 {self.high_score}", "#7dd3fc", 12)
        pill(QRectF(w - 22 - rw, 10, rw, 34), "#f59e0b" if self.shuffles_left > 3 else "#ef4444", f"🔀 ПЕРЕСТАНОВКИ: {self.shuffles_left}/10", "#fbbf24" if self.shuffles_left > 3 else "#f87171")

        tw, th = self._tile_geom(w, h)
        if not self.is_paused:
            theme_list = THEMES[self.current_theme]
            for r in range(1, self.rows + 1):
                for c in range(1, self.cols + 1):
                    val = self.grid[r][c]
                    if val == "":
                        continue
                    x = self.margin_x + (c - 1) * tw
                    y = self.margin_y + (r - 1) * th
                    rect = QRectF(x + 2.5, y + 2.5, tw - 5.0, th - 5.0)
                    is_sel = (self.selected == (r, c))

                    is_hint = (self.hint_pair is not None and (r, c) in self.hint_pair)
                    if is_sel:
                        rect.adjust(-2.0, -2.0, 2.0, 2.0)

                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(0, 0, 0, 100))
                    p.drawRoundedRect(rect.translated(2.5, 3.5), 9, 9)

                    if is_sel:
                        c_top, c_bot, brd = QColor("#fde047"), QColor("#eab308"), QColor("#ffffff")
                    elif is_hint:
                        c_top, c_bot, brd = QColor("#67e8f9"), QColor("#06b6d4"), QColor("#ffffff")
                    elif self.colored_tiles and val in theme_list:
                        base_c = QColor(TILE_BG_PALETTE[theme_list.index(val) % len(TILE_BG_PALETTE)])
                        c_top, c_bot, brd = base_c.lighter(110), base_c.darker(112), base_c.darker(140)
                    else:
                        mc = QColor(self.mono_tile_color); c_top, c_bot, brd = mc.lighter(112), mc.darker(115), mc.darker(145)

                    tg = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                    tg.setColorAt(0.0, c_top)
                    tg.setColorAt(1.0, c_bot)
                    p.setBrush(QBrush(tg))
                    p.setPen(QPen(brd, 2.2 if (is_sel or is_hint) else 1.2))
                    p.drawRoundedRect(rect, 9, 9)

                    cache=getattr(self,"_tpix",{})
                    if val not in cache:
                        code="_".join(f"{ord(x):x}" for x in val if ord(x)!=0xfe0f)
                        sp=os.path.join(self.get_resource_dir(),"tile_sprites",f"t_{code}.png")
                        cache[val]=QPixmap(sp) if os.path.exists(sp) else QPixmap()
                        self._tpix=cache
                    pix=cache[val]
                    if not pix.isNull():
                        pad=max(3.0,min(tw,th)*0.13)
                        tr=rect.adjusted(pad,pad,-pad,-pad)
                        sc=pix.scaled(int(tr.width()),int(tr.height()),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                        p.drawPixmap(int(tr.x()+(tr.width()-sc.width())/2),int(tr.y()+(tr.height()-sc.height())/2),sc)
                    else:
                        p.setFont(QFont("Ubuntu",max(10,int(min(tw,th)*0.4))))
                        p.setPen(QColor("#0f172a"))
                        p.drawText(rect,Qt.AlignmentFlag.AlignCenter,val)

            if getattr(self, "hint_path", None) and len(self.hint_path) >= 2 and not self.lightning_path:
                hp = QPainterPath()
                min_x, max_x = self.margin_x - 3.0, w - self.margin_x + 3.0
                min_y, max_y = self.margin_y - 3.0, h - self.timer_height - 19.0
                for i, (pr, pc) in enumerate(self.hint_path):
                    px = max(min_x, min(max_x, self.margin_x + (pc - 0.5) * tw))
                    py = max(min_y, min(max_y, self.margin_y + (pr - 0.5) * th))
                    hp.moveTo(px, py) if i == 0 else hp.lineTo(px, py)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(239, 68, 68, 235), 4.6, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.drawPath(hp)

            if self.lightning_path and len(self.lightning_path) >= 2:
                pp = QPainterPath()
                min_x, max_x = self.margin_x - 3.0, w - self.margin_x + 3.0
                min_y, max_y = self.margin_y - 3.0, h - self.timer_height - 19.0
                for i, (pr, pc) in enumerate(self.lightning_path):
                    px = max(min_x, min(max_x, self.margin_x + (pc - 0.5) * tw))
                    py = max(min_y, min(max_y, self.margin_y + (pr - 0.5) * th))
                    pp.moveTo(px, py) if i == 0 else pp.lineTo(px, py)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(56, 189, 248, 130), 9.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.drawPath(pp)
                p.setPen(QPen(QColor("#ffffff"), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.drawPath(pp)
        else:
            p.setPen(QPen(QColor("#38bdf8"), 2))
            p.setBrush(QColor(15, 23, 42, 225))
            box = QRectF(w / 2 - 220, h / 2 - 70, 440, 140)
            p.drawRoundedRect(box, 18, 18)
            p.setPen(QColor("#f8fafc"))
            p.setFont(QFont("Ubuntu", 24, QFont.Weight.Bold))
            p.drawText(QRectF(box.x(), box.y() + 18, box.width(), 50), Qt.AlignmentFlag.AlignCenter, "⏸️ ПАУЗА")
            p.setPen(QColor("#94a3b8"))
            p.setFont(QFont("Ubuntu", 12))
            p.drawText(QRectF(box.x(), box.y() + 75, box.width(), 40), Qt.AlignmentFlag.AlignCenter, "Натисни [Esc] або клікни для продовження")

        bar_rect = QRectF(self.margin_x, h - self.timer_height - 6, w - 2 * self.margin_x, self.timer_height - 4)
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(QColor(15, 23, 42, 200))
        p.drawRoundedRect(bar_rect, 7, 7)
        ratio = 1.0 if self.difficulty == "training" else max(0.0, min(1.0, self.time_left / max(1, self.max_time)))
        if ratio > 0:
            fill_w = (bar_rect.width() - 4) * ratio
            t_col = QColor("#38bdf8") if self.difficulty == "training" else (QColor("#22c55e") if ratio > 0.45 else (QColor("#f59e0b") if ratio > 0.2 else QColor("#ef4444")))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(t_col)
            p.drawRoundedRect(QRectF(bar_rect.x() + 2, bar_rect.y() + 2, fill_w, bar_rect.height() - 4), 5, 5)
        p.setPen(QColor("#ffffff"))
        p.setFont(QFont("Ubuntu", 10, QFont.Weight.Bold))
        t_lbl = "РЕЖИМ ТРЕНУВАННЯ (БЕЗ ОБМЕЖЕННЯ ЧАСУ)" if self.difficulty == "training" else f"ЧАС: {int(self.time_left)} с"
        p.drawText(bar_rect, Qt.AlignmentFlag.AlignCenter, t_lbl)

    def load_leaderboard(self):
        if os.path.exists(self.highscore_file):
            try:
                return json.load(open(self.highscore_file, encoding="utf-8"))
            except Exception:
                pass
        return []

    def save_leaderboard(self):
        try:
            json.dump(self.leaderboard[:10], open(self.highscore_file, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        except Exception:
            pass

    def record_current_score(self):
        if self.score <= 0:
            return
        self.leaderboard.append({"score": self.score, "level": self.level, "diff": self.difficulty})
        self.leaderboard.sort(key=lambda x: x["score"], reverse=True)
        self.leaderboard = self.leaderboard[:10]
        self.save_leaderboard()

    def show_leaderboard(self):
        if not self.leaderboard:
            QMessageBox.information(self, "Таблиця рекордів 🏆", "Рекордів поки немає. Зіграйте першу партію!")
            return
        lines = [f"{i+1}. {it['score']} очок — Рівень {it['level']} ({it['diff']})" for i, it in enumerate(self.leaderboard)]
        QMessageBox.information(self, "Таблиця рекордів 🏆", "\n".join(lines))

    def save_game(self):
        path, _ = QFileDialog.getSaveFileName(self, "Зберегти гру", self.get_base_dir(), "JSON (*.json)")
        if path:
            data = {"level": self.level, "score": self.score, "shuffles": self.shuffles_left, "time": self.time_left, "theme": self.current_theme, "diff": self.difficulty, "grid": self.grid}
            json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False)

    def load_game(self):
        path, _ = QFileDialog.getOpenFileName(self, "Завантажити гру", self.get_base_dir(), "JSON (*.json)")
        if path and os.path.exists(path):
            d = json.load(open(path, encoding="utf-8"))
            self.level, self.score, self.shuffles_left = d["level"], d["score"], d["shuffles"]
            self.time_left, self.current_theme, self.difficulty, self.grid = d["time"], d["theme"], d["diff"], d["grid"]
            self.selected = None
            self.hint_pair = None
            self.canvas.update()

    def show_rules(self):
        QMessageBox.information(self, "Правила гри", "Знаходьте пари однакових плиток, які можна з'єднати лінією не більше ніж із двома поворотами на 90°.\n\n• 8 рівнів із різними напрямками гравітації.\n• За кожен пройдений рівень додається +1 перемішування.\n• Гарячі клавіші: F1 — підказка, F5 — перемішати, Esc — пауза.")

    def show_about(self):
        QMessageBox.information(self, "Про програму", "Знайти пару — Класична кампанія (PyQt6)\nВерсія 1.0.0\n\nСучасна аркадна головоломка з 5 темами оформлення, 8 рівнями кампанії та синтезованим звуком.")

class UkTranslator(QTranslator):
    _MAP = {
        "&OK": "Гаразд", "OK": "Гаразд", "&Cancel": "Скасувати", "Cancel": "Скасувати",
        "&Yes": "Так", "&No": "Ні", "Close": "Закрити", "Apply": "Застосувати",
        "&Basic colors": "Базові кольори", "&Custom colors": "Власні кольори",
        "&Define Custom Colors >>": "Визначити власний колір >>",
        "&Add to Custom Colors": "Додати до власних кольорів",
        "&Pick Screen Color": "Піпетка (колір з екрана)",
        "Hu&e:": "Відтінок:", "&Sat:": "Насиченість:", "&Val:": "Яскравість:",
        "&Red:": "Червоний:", "&Green:": "Зелений:", "&Blue:": "Синій:",
        "A&lpha channel:": "Прозорість:", "&HTML:": "HTML-код:", "Select Color": "Оберіть колір",
    }
    def translate(self, ctx, src, dis=None, n=-1):
        return self._MAP.get(src, "")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    QLocale.setDefault(QLocale(QLocale.Language.Ukrainian, QLocale.Country.Ukraine))
    _tr = UkTranslator(app)
    app.installTranslator(_tr)
    win = ZnaytyParuGame()
    if not win.windowIcon().isNull():
        app.setWindowIcon(win.windowIcon())
    app.applicationStateChanged.connect(lambda st: win.auto_resume() if st == Qt.ApplicationState.ApplicationActive else win.auto_pause())
    win.show()
    sys.exit(app.exec())
