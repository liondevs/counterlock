import sys
import os
import json
import asyncio
import difflib
import re
import warnings
warnings.filterwarnings('ignore')

import cv2
import numpy as np
import mss
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QFrame, QScrollArea, QSystemTrayIcon, QMenu
)
from PyQt6.QtGui import QPixmap, QMouseEvent, QCursor, QIcon, QAction
from PyQt6.QtCore import Qt, pyqtSignal, QThread, QPoint, QRect

HERO_LIST = [
    'ABRAMS', 'APOLLO', 'BILLY', 'CALICO', 'THE DOORMAN', 'DRIFTER',
    'DYNAMO', 'GRAVES', 'GREY TALON', 'HAZE', 'HOLIDAY', 'INFERNUS',
    'IVY', 'KELVIN', 'LADY GEIST', 'LASH', 'MCGINNIS', 'MINA',
    'MIRAGE', 'MO & KRILL', 'PAIGE', 'PARADOX', 'POCKET', 'REM',
    'SEVEN', 'SHIV', 'SILVER', 'SINCLAIR', 'VENATOR', 'VINDICTA',
    'VISCOUS', 'VYPER', 'WARDEN', 'WRAITH', 'YAMATO', 'VICTOR', 'CELESTE'
]

# Signature in-game colors for each Deadlock hero
HERO_COLORS = {
    'ABRAMS': '#5dade2',      # Steel / Cyan Blue
    'APOLLO': '#e74c3c',      # Solar Crimson
    'BEBOP': '#f39c12',       # Robot Brass / Orange
    'BILLY': '#e67e22',       # Brawler Amber
    'CALICO': '#bb8fce',      # Mystic Purple
    'CELESTE': '#a569bd',     # Star Violet
    'THE DOORMAN': '#e59866', # Warm Copper
    'DRIFTER': '#e74c3c',     # Fiery Crimson
    'DYNAMO': '#58d68d',      # Kinetic Green/Teal
    'GRAVES': '#f1c40f',      # Gold / Mustard
    'GREY TALON': '#85c1e9',  # Spirit Bow Cyan
    'HAZE': '#af7ac5',        # Smoke Violet
    'HOLIDAY': '#f8c471',     # Sand Gold
    'INFERNUS': '#ff5722',    # Blazing Orange/Flame
    'IVY': '#52be80',         # Vine Green
    'KELVIN': '#76d7c4',      # Frost Ice Blue
    'LADY GEIST': '#a2d9ce',  # Soul Mist Mint
    'LASH': '#eb984e',        # Whip Ochre
    'MCGINNIS': '#dc7633',    # Forge Copper
    'MINA': '#d7bde2',        # Lavender
    'MIRAGE': '#f48fb1',      # Sand Rose
    'MO & KRILL': '#f5b041',  # Burrow Amber
    'PAIGE': '#f0b27a',       # Parchment Warm
    'PARADOX': '#48c9b0',     # Chrono Teal
    'POCKET': '#9b59b6',      # Suit Purple
    'REM': '#5dade2',         # Dream Blue
    'SEVEN': '#f4d03f',       # Lightning Yellow
    'SHIV': '#ec7063',        # Blood Crimson
    'SILVER': '#f5cba7',      # Wolf Silver/Tan
    'SINCLAIR': '#9b59b6',    # Tophat Violet
    'VENATOR': '#e59866',     # Hunter Tan
    'VICTOR': '#d5dbdb',      # Iron Steel
    'VINDICTA': '#85c1e9',    # Sniper Ghost Cyan
    'VISCOUS': '#2ecc71',     # Slime Green
    'VYPER': '#f39c12',       # Venom Gold/Orange
    'WARDEN': '#85929e',      # Law Blue-Grey
    'WRAITH': '#f06292',      # Card Magenta
    'YAMATO': '#e91e63'       # Blade Rose/Magenta
}

def normalize_text(text):
    return re.sub(r'[^A-Za-z0-9&]+', '', str(text)).upper()

def get_hero_color(hero_name):
    clean = hero_name.upper().strip()
    return HERO_COLORS.get(clean, '#ffd980')

def get_hero_image_path(hero_name, assets_dir):
    clean = re.sub(r'[^a-z0-9]+', '', hero_name.lower())
    mapping = {
        'mcginnis': 'maginnis.png',
        'greytalon': 'graytalon.png',
        'graytalon': 'graytalon.png',
        'mokrill': 'mokrill.png',
        'moandkrill': 'mokrill.png',
        'thedoorman': 'thedoorman.png',
        'ladygeist': 'ladygeist.png'
    }
    filename = mapping.get(clean, f"{clean}.png")
    path = os.path.join(assets_dir, filename)
    if os.path.exists(path):
        return path
    return None


class OCRScanner:
    def __init__(self):
        self.engine = None
        
        # 1. Windows native OCR
        if sys.platform == 'win32':
            try:
                import winocr
                self.winocr = winocr
                self.engine = 'winocr'
                print("[OCR Engine] Using Windows native OCR (winocr - fastest & highest accuracy)")
            except Exception:
                pass
                
        # 2. EasyOCR for Linux / fallback
        if self.engine is None:
            try:
                import easyocr
                self.reader = easyocr.Reader(['en'], gpu=False)
                self.engine = 'easyocr'
                print("[OCR Engine] Using EasyOCR (Linux cross-platform engine)")
            except Exception as e:
                raise RuntimeError(f"Could not initialize OCR engine: {e}")

    def find_heroes_in_frame(self, img_bgr):
        found = {} # hero -> min_x
        
        if self.engine == 'winocr':
            async def _run():
                return await self.winocr.recognize_cv2(img_bgr, 'en')
            res = asyncio.run(_run())
            
            for line in res.lines:
                line_norm = normalize_text(line.text)
                line_x = min([float(w.bounding_rect.x) for w in line.words]) if line.words else 0.0
                
                for hero in HERO_LIST:
                    clean_h = normalize_text(hero)
                    if clean_h == line_norm or clean_h in line_norm:
                        if hero not in found or line_x < found[hero]:
                            found[hero] = line_x
                        continue
                    ratio = difflib.SequenceMatcher(None, clean_h, line_norm).ratio()
                    if ratio >= 0.80:
                        if hero not in found or line_x < found[hero]:
                            found[hero] = line_x
                            
        elif self.engine == 'easyocr':
            res = self.reader.readtext(img_bgr)
            for bbox, text, prob in res:
                line_norm = normalize_text(text)
                line_x = float(bbox[0][0])
                
                for hero in HERO_LIST:
                    clean_h = normalize_text(hero)
                    if clean_h == line_norm or clean_h in line_norm:
                        if hero not in found or line_x < found[hero]:
                            found[hero] = line_x
                        continue
                    ratio = difflib.SequenceMatcher(None, clean_h, line_norm).ratio()
                    if ratio >= 0.80:
                        if hero not in found or line_x < found[hero]:
                            found[hero] = line_x
                            
        return found


class CaptureThread(QThread):
    heroes_detected_signal = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.sct = mss.MSS()
        self.monitor = self.sct.monitors[1] # Primary monitor
        self.scanner = OCRScanner()
        
        # Target top right area where the 6 enemy names appear on TAB
        self.capture_region = {
            "top": self.monitor["top"] + int(self.monitor["height"] * 0.02),
            "left": self.monitor["left"] + int(self.monitor["width"] * 0.48),
            "width": int(self.monitor["width"] * 0.50),
            "height": int(self.monitor["height"] * 0.22)
        }
        self.running = True
        self.accumulated_heroes = {}

    def restart_scan(self):
        self.accumulated_heroes = {}
        self.running = True
        if not self.isRunning():
            self.start()
        print("\n[Scan] Restarted for a new match. Hold TAB in-game to detect enemies.")

    def run(self):
        print("\nReady! Scan is running every 1 second. Press/hold TAB in-game to show hero names.")
        
        while self.running:
            try:
                # Capture screen
                sct_img = self.sct.grab(self.capture_region)
                img = np.array(sct_img)
                img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
                
                frame_heroes = self.scanner.find_heroes_in_frame(img_bgr)
                
                if frame_heroes:
                    for hero, x_pos in frame_heroes.items():
                        if hero not in self.accumulated_heroes:
                            self.accumulated_heroes[hero] = x_pos
                            print(f"[Hero Detected] {hero} ({len(self.accumulated_heroes)}/6)")
                        else:
                            self.accumulated_heroes[hero] = min(self.accumulated_heroes[hero], x_pos)
                            
                    # Sort strictly from left to right
                    ordered_heroes = [h[0] for h in sorted(self.accumulated_heroes.items(), key=lambda item: item[1])]
                    self.heroes_detected_signal.emit(ordered_heroes)
                    
                    # Stop thread once we accumulated all 6 enemy heroes
                    if len(self.accumulated_heroes) >= 6:
                        print(f"\n[OK] Successfully detected all 6 enemy heroes (Left -> Right): {ordered_heroes}")
                        print("Stopping screen capture to save CPU. Overlay will remain locked on screen.")
                        break
                        
            except Exception as e:
                print(f"OCR scan error: {e}")
                
            # Scan every 1 second
            QThread.msleep(1000)

    def stop(self):
        self.running = False
        self.wait()


class HeroInteractiveRow(QFrame):
    """
    Clean, compact hero row with avatar image and hero name in their in-game signature color.
    Clicking expands all counter items with Item name, Category badge, and Why/Effect explanation.
    """
    def __init__(self, hero_name, counter_data, assets_dir, parent=None):
        super().__init__(parent)
        self.is_expanded = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        
        hero_color = get_hero_color(hero_name)
        
        self.setStyleSheet("""
            HeroInteractiveRow {
                background-color: rgba(22, 30, 26, 200);
                border: 1px solid #2b3b33;
                border-radius: 7px;
            }
            HeroInteractiveRow:hover {
                background-color: rgba(32, 45, 38, 240);
                border: 1px solid #4d6657;
            }
        """)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 4, 6, 4)
        main_layout.setSpacing(3)
        
        # Header Row (Avatar + Name with Hero's Signature Color)
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)
        header_row.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        
        # Avatar (compact 32x32 with hero color accent border)
        img_path = get_hero_image_path(hero_name, assets_dir)
        avatar_label = QLabel()
        avatar_label.setFixedSize(32, 32)
        if img_path and os.path.exists(img_path):
            pixmap = QPixmap(img_path).scaled(30, 30, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            avatar_label.setPixmap(pixmap)
            avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        else:
            avatar_label.setText("?")
            avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
        avatar_label.setStyleSheet(f"""
            QLabel {{
                background-color: #121815;
                border: 1.5px solid {hero_color};
                border-radius: 4px;
            }}
        """)
        header_row.addWidget(avatar_label)
        
        # Name Label in hero's specific color
        name_label = QLabel(hero_name.upper())
        name_label.setStyleSheet(f"""
            QLabel {{
                color: {hero_color};
                font-size: 13px;
                font-weight: 900;
                letter-spacing: 0.8px;
                font-family: 'Segoe UI', 'Trebuchet MS', 'Arial', sans-serif;
                background: transparent;
                border: none;
            }}
        """)
        header_row.addWidget(name_label)
        header_row.addStretch()
        
        main_layout.addLayout(header_row)
        
        # Expandable Advice Box (Hidden by default until clicked)
        self.advice_box = QFrame()
        self.advice_box.hide()
        self.advice_box.setStyleSheet("""
            QFrame#AdviceBox {
                background-color: transparent;
                border: none;
                margin-top: 2px;
            }
        """)
        self.advice_box.setObjectName("AdviceBox")
        
        adv_layout = QVBoxLayout(self.advice_box)
        adv_layout.setContentsMargins(0, 2, 0, 2)
        adv_layout.setSpacing(4)
        
        if isinstance(counter_data, list):
            for item_info in counter_data:
                item_frame = QFrame()
                item_frame.setStyleSheet("""
                    QFrame {
                        background-color: #141f19;
                        border: 1px solid #2d3e35;
                        border-radius: 5px;
                    }
                """)
                item_layout = QVBoxLayout(item_frame)
                item_layout.setContentsMargins(6, 4, 6, 4)
                item_layout.setSpacing(2)
                
                top_line = QHBoxLayout()
                top_line.setContentsMargins(0, 0, 0, 0)
                
                # Item name
                name_lbl = QLabel(item_info.get('item', ''))
                name_lbl.setStyleSheet("color: #ffd980; font-size: 12px; font-weight: bold; background: transparent; border: none;")
                top_line.addWidget(name_lbl)
                top_line.addStretch()
                
                # Category badge
                category = item_info.get('category', '')
                if category:
                    cat_lbl = QLabel(category)
                    is_avoid = 'avoid' in category.lower()
                    if is_avoid:
                        cat_style = "color: #fca5a5; background: #3d1c1f; border: 1px solid #6e2c32;"
                    else:
                        cat_style = "color: #8cd6b7; background: #1c2e28; border: 1px solid #2e4a40;"
                    cat_lbl.setStyleSheet(f"{cat_style} border-radius: 3px; padding: 1px 5px; font-size: 9px; font-weight: bold;")
                    top_line.addWidget(cat_lbl)
                    
                item_layout.addLayout(top_line)
                
                # Effect description
                effect = item_info.get('effect', '')
                if effect:
                    eff_lbl = QLabel(effect)
                    eff_lbl.setStyleSheet("color: #c7d9ce; font-size: 11px; background: transparent; border: none;")
                    eff_lbl.setWordWrap(True)
                    item_layout.addWidget(eff_lbl)
                    
                adv_layout.addWidget(item_frame)
        else:
            # Plain string fallback
            clean_counter = str(counter_data)
            prefix = f"{hero_name.upper()} COUNTERS:"
            if clean_counter.upper().startswith(prefix):
                clean_counter = clean_counter[len(prefix):].strip()
            if clean_counter.startswith(":"):
                clean_counter = clean_counter[1:].strip()
                
            adv_frame = QFrame()
            adv_frame.setStyleSheet("background-color: #15201a; border: 1px solid #364a3e; border-radius: 5px;")
            l = QVBoxLayout(adv_frame)
            l.setContentsMargins(6, 4, 6, 4)
            lbl = QLabel(clean_counter)
            lbl.setStyleSheet("color: #e0d8b4; font-size: 11px; font-weight: 600; background: transparent; border: none;")
            lbl.setWordWrap(True)
            l.addWidget(lbl)
            adv_layout.addWidget(adv_frame)
            
        main_layout.addWidget(self.advice_box)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_expanded = not self.is_expanded
            self.advice_box.setVisible(self.is_expanded)
            event.accept()
        else:
            super().mousePressEvent(event)


class OverlayWindow(QWidget):
    """
    Freely resizable and draggable frameless overlay with 60% opacity.
    """
    BORDER_MARGIN = 8

    def __init__(self, counters_file, assets_dir, settings_file):
        super().__init__()
        self.counters_file = counters_file
        self.assets_dir = assets_dir
        self.settings_file = settings_file
        self.counters_data = self.load_counters()
        self.current_heroes = []
        
        self.drag_position = None
        self.active_edge = None
        self.start_geometry = None
        self.start_mouse_pos = None

        self.setMinimumSize(180, 100)
        self.setMouseTracking(True)
        self.initUI()
        self.load_settings()

    def load_counters(self):
        if os.path.exists(self.counters_file):
            try:
                with open(self.counters_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading counters: {e}")
        return {}

    def initUI(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowOpacity(0.60)

        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(self.BORDER_MARGIN, self.BORDER_MARGIN, self.BORDER_MARGIN, self.BORDER_MARGIN)

        # Single Card Frame container
        self.card_container = QFrame(self)
        self.card_container.setStyleSheet("""
            QFrame#MainCard {
                background-color: rgba(18, 24, 21, 248);
                border: 1.5px solid #33443b;
                border-radius: 10px;
            }
        """)
        self.card_container.setObjectName("MainCard")
        
        card_layout = QVBoxLayout(self.card_container)
        card_layout.setContentsMargins(8, 6, 8, 6)
        card_layout.setSpacing(4)

        # Header Title Bar (Drag Area)
        self.header_bar = QWidget()
        header_layout = QHBoxLayout(self.header_bar)
        header_layout.setContentsMargins(2, 2, 2, 2)
        
        title_label = QLabel("ENEMY COUNTERS")
        title_label.setStyleSheet("""
            QLabel {
                color: #ffaa00;
                font-size: 11px;
                font-weight: bold;
                letter-spacing: 0.8px;
                font-family: 'Segoe UI', sans-serif;
            }
        """)
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        
        hint_label = QLabel("Drag | Resize")
        hint_label.setStyleSheet("color: #647d70; font-size: 9px;")
        header_layout.addWidget(hint_label)
        
        card_layout.addWidget(self.header_bar)

        # Scroll Area for Heroes
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: rgba(10, 15, 12, 100);
                width: 5px;
                margin: 0px;
                border-radius: 2px;
            }
            QScrollBar::handle:vertical {
                background: #3a5043;
                min-height: 15px;
                border-radius: 2px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet("background: transparent;")
        self.heroes_list_layout = QVBoxLayout(self.scroll_content)
        self.heroes_list_layout.setContentsMargins(0, 0, 0, 0)
        self.heroes_list_layout.setSpacing(3)
        
        # Initial placeholder hint before TAB
        self.placeholder_label = QLabel("Hold TAB in-game\nto detect enemies...")
        self.placeholder_label.setStyleSheet("""
            QLabel {
                color: #7b9487;
                font-size: 11px;
                font-weight: 500;
                padding: 10px;
                qproperty-alignment: AlignCenter;
            }
        """)
        self.heroes_list_layout.addWidget(self.placeholder_label)
        
        self.scroll_area.setWidget(self.scroll_content)
        card_layout.addWidget(self.scroll_area)
        
        self.root_layout.addWidget(self.card_container)

    def _get_edge_at(self, pos: QPoint):
        x, y = pos.x(), pos.y()
        w, h = self.width(), self.height()
        m = self.BORDER_MARGIN + 2

        left = x <= m
        right = x >= w - m
        top = y <= m
        bottom = y >= h - m

        if top and left: return 'top_left'
        if top and right: return 'top_right'
        if bottom and left: return 'bottom_left'
        if bottom and right: return 'bottom_right'
        if left: return 'left'
        if right: return 'right'
        if top: return 'top'
        if bottom: return 'bottom'
        return None

    def _set_cursor_for_edge(self, edge):
        if edge in ('top_left', 'bottom_right'):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edge in ('top_right', 'bottom_left'):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif edge in ('left', 'right'):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edge in ('top', 'bottom'):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self.unsetCursor()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            edge = self._get_edge_at(event.pos())
            if edge:
                self.active_edge = edge
                self.start_geometry = self.geometry()
                self.start_mouse_pos = event.globalPosition().toPoint()
            else:
                self.drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if not event.buttons():
            edge = self._get_edge_at(event.pos())
            self._set_cursor_for_edge(edge)
            return

        if self.active_edge and self.start_geometry and self.start_mouse_pos:
            delta = event.globalPosition().toPoint() - self.start_mouse_pos
            rect = QRect(self.start_geometry)
            min_w, min_h = self.minimumWidth(), self.minimumHeight()

            if 'left' in self.active_edge:
                new_w = max(min_w, rect.width() - delta.x())
                rect.setLeft(rect.right() - new_w)
            if 'right' in self.active_edge:
                rect.setWidth(max(min_w, rect.width() + delta.x()))
            if 'top' in self.active_edge:
                new_h = max(min_h, rect.height() - delta.y())
                rect.setTop(rect.bottom() - new_h)
            if 'bottom' in self.active_edge:
                rect.setHeight(max(min_h, rect.height() + delta.y()))

            self.setGeometry(rect)
            self.save_settings()
            event.accept()
            return

        if event.buttons() == Qt.MouseButton.LeftButton and self.drag_position is not None:
            self.move(event.globalPosition().toPoint() - self.drag_position)
            self.save_settings()
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent):
        self.drag_position = None
        self.active_edge = None
        self.start_geometry = None
        self.start_mouse_pos = None
        self.save_settings()

    def reset_position(self):
        screen = QApplication.primaryScreen().geometry()
        default_w, default_h = 280, 320
        self.setGeometry(screen.width() - default_w - 20, screen.height() - default_h - 40, default_w, default_h)
        self.save_settings()

    def load_settings(self):
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    x = data.get('x')
                    y = data.get('y')
                    w = data.get('width', 280)
                    h = data.get('height', 320)
                    if x is not None and y is not None:
                        self.setGeometry(x, y, max(180, w), max(100, h))
                        return
            except Exception as e:
                print(f"Error loading settings: {e}")
                
        self.reset_position()

    def save_settings(self):
        try:
            geo = self.geometry()
            data = {
                'x': geo.x(),
                'y': geo.y(),
                'width': geo.width(),
                'height': geo.height()
            }
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def update_heroes(self, detected_heroes):
        if detected_heroes == self.current_heroes:
            return
            
        self.current_heroes = detected_heroes
        self.counters_data = self.load_counters()
        
        # Clear existing hero widgets
        for i in reversed(range(self.heroes_list_layout.count())): 
            widgetToRemove = self.heroes_list_layout.itemAt(i).widget()
            if widgetToRemove is not None:
                widgetToRemove.setParent(None)
                
        if self.current_heroes:
            for hero in self.current_heroes:
                counter_data = self.counters_data.get(hero, f"{hero} COUNTERS: None defined.")
                row = HeroInteractiveRow(
                    hero_name=hero,
                    counter_data=counter_data,
                    assets_dir=self.assets_dir
                )
                self.heroes_list_layout.addWidget(row)
        else:
            self.heroes_list_layout.addWidget(self.placeholder_label)


def setup_tray_icon(app, overlay, capture_thread, assets_dir):
    """
    Sets up the System Tray Icon with clean text actions.
    """
    icon_path = get_hero_image_path('infernus', assets_dir)
    tray_icon = QIcon(icon_path) if icon_path and os.path.exists(icon_path) else QIcon()
    
    tray = QSystemTrayIcon(tray_icon, app)
    tray.setToolTip("Deadlock Hero Counters Overlay")

    # Context Menu on Right Click (Clean text without icons)
    menu = QMenu()
    menu.setStyleSheet("""
        QMenu {
            background-color: #16201b;
            color: #e0d8b4;
            border: 1px solid #364a3e;
            border-radius: 6px;
            padding: 4px;
            font-size: 13px;
        }
        QMenu::item {
            padding: 6px 16px;
            border-radius: 4px;
        }
        QMenu::item:selected {
            background-color: #27382f;
            color: #ffaa00;
        }
        QMenu::separator {
            height: 1px;
            background: #2b3b33;
            margin: 4px 8px;
        }
    """)

    title_action = QAction("CounterLock", menu)
    title_action.setEnabled(False)
    menu.addAction(title_action)
    menu.addSeparator()

    # Toggle Visibility
    def toggle_visibility():
        if overlay.isVisible():
            overlay.hide()
        else:
            overlay.show()
            
    toggle_action = QAction("Покажи / Скрий Овърлей (Show/Hide)", menu)
    toggle_action.triggered.connect(toggle_visibility)
    menu.addAction(toggle_action)

    # Rescan / Next match
    rescan_action = QAction("Нов мач (Rescan New Match)", menu)
    rescan_action.triggered.connect(capture_thread.restart_scan)
    menu.addAction(rescan_action)

    # Reset position
    reset_action = QAction("Възстанови позиция (Reset Position)", menu)
    reset_action.triggered.connect(overlay.reset_position)
    menu.addAction(reset_action)

    menu.addSeparator()

    # Exit application
    def quit_application():
        print("\n[Exit] Exiting CounterLock...")
        capture_thread.stop()
        tray.hide()
        app.quit()

    exit_action = QAction("Изход (Exit)", menu)
    exit_action.triggered.connect(quit_application)
    menu.addAction(exit_action)

    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: toggle_visibility() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.show()
    return tray


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    
    # Path resolution supporting both source run and PyInstaller .exe / Linux binary
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
        bundle_dir = getattr(sys, '_MEIPASS', base_dir)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        bundle_dir = base_dir
    
    assets_dir = os.path.join(base_dir, 'assets')
    if not os.path.exists(assets_dir):
        assets_dir = os.path.join(bundle_dir, 'assets')
        
    counters_file = os.path.join(base_dir, 'counters.json')
    if not os.path.exists(counters_file):
        counters_file = os.path.join(bundle_dir, 'counters.json')
        
    settings_file = os.path.join(base_dir, 'settings.json')
    
    overlay = OverlayWindow(counters_file, assets_dir, settings_file)
    overlay.show()
    
    capture_thread = CaptureThread()
    capture_thread.heroes_detected_signal.connect(overlay.update_heroes)
    capture_thread.start()
    
    tray = setup_tray_icon(app, overlay, capture_thread, assets_dir)
    
    sys.exit(app.exec())
