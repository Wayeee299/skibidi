import pygame
import sys
import json
import os
import random
import math
import array

# Initialize Pygame & Mixer
pygame.init()
sfx_enabled = True
try:
    pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
except Exception:
    sfx_enabled = False

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 820
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Just a normal farm game")

# Colors (RGB)
GREEN = (46, 139, 87)
DARK_GREEN = (24, 75, 40)
BROWN = (120, 66, 18)
WET_BROWN = (70, 35, 10)
WHITE = (255, 255, 255)
BLACK = (20, 20, 20)
GRAY = (200, 200, 200)
YELLOW = (255, 223, 0)

# Fonts
font = pygame.font.SysFont("Arial", 14)
font_bold = pygame.font.SysFont("Arial", 16, bold=True)
font_title = pygame.font.SysFont("Arial", 40, bold=True)
font_btn = pygame.font.SysFont("Arial", 28, bold=True)

SAVE_FILE = "farm_save_advanced.json"

# --- PROCEDURAL SFX GENERATOR ---
def _make_tone_sound(freq_start, freq_end, duration_s, volume=0.18, wave_type="sine"):
    if not sfx_enabled or not pygame.mixer.get_init():
        return None
    sample_rate = 22050
    n_samples = max(1, int(sample_rate * duration_s))
    buf = array.array("h")
    phase = 0.0
    for i in range(n_samples):
        t = i / n_samples
        freq = freq_start + (freq_end - freq_start) * t
        phase += (2.0 * math.pi * freq) / sample_rate
        envelope = (1.0 - t) ** 1.4
        if wave_type == "square":
            raw = 1.0 if math.sin(phase) >= 0 else -1.0
        else:
            raw = math.sin(phase)
        val = int(32767 * volume * envelope * raw)
        buf.append(max(-32767, min(32767, val)))
    try:
        return pygame.mixer.Sound(buffer=buf.tobytes())
    except Exception:
        return None

SFX_SOUNDS = {
    "click": _make_tone_sound(520, 640, 0.05, 0.12, "sine"),
    "plant": _make_tone_sound(320, 480, 0.08, 0.15, "sine"),
    "water": _make_tone_sound(700, 380, 0.11, 0.14, "sine"),
    "harvest": _make_tone_sound(440, 880, 0.13, 0.17, "sine"),
    "coin": _make_tone_sound(780, 1180, 0.12, 0.17, "square"),
    "cook": _make_tone_sound(390, 740, 0.18, 0.18, "sine"),
    "achievement": _make_tone_sound(587, 1175, 0.25, 0.20, "square"),
    "mutate": _make_tone_sound(420, 1320, 0.28, 0.20, "sine")
}

def play_sfx(name):
    if not sfx_enabled or not pygame.mixer.get_init():
        return
    snd = SFX_SOUNDS.get(name)
    if snd is not None:
        try:
            snd.play()
        except Exception:
            pass

# Game States & Mode
game_state = "MENU"  # "MENU", "NEW_GAME_SELECT", "PLAYING"
game_mode = "NORMAL"  # "NORMAL" or "HARDCORE"

# UI Panel Collapse Flags
hide_kitchen_panel = False
hide_right_panel = False

# Time, Season, Weather
player_gold = 200
day_time_counter = 0
DAY_DURATION = 2400
is_night = False

current_weather = "Sunny"
weather_timer = 0
WEATHER_DURATION = 900

SEASONS = ["Spring", "Summer", "Autumn", "Winter"]
current_season_idx = 0
season_timer = 0
SEASON_DURATION = 4800

# Visual Banner for Season / Weather transitions
transition_banner_text = ""
transition_banner_sub = ""
transition_banner_color = (255, 235, 140)
transition_banner_timer = 0

def show_transition_banner(title, sub, color=(255, 235, 140), duration=210):
    global transition_banner_text, transition_banner_sub, transition_banner_color, transition_banner_timer
    transition_banner_text = title
    transition_banner_sub = sub
    transition_banner_color = color
    transition_banner_timer = duration

# Upgrades & Helper Bob
has_big_water_can = False
has_fertilizer = False
has_worker = False
worker_timer = 0
WORKER_DURATION = 5400
bob_action_cooldown = 0
coming_soon_triggered = False

MAX_BOB_LEVEL = 5
bob_upgrades = {
    "speed": 0,
    "shift": 0,
    "priority": 0,
    "autosell": 0,
    "watering": 0
}

BOB_UPGRADE_SPECS = [
    {"key": "speed", "title": "Work Speed", "base_cost": 220, "step_cost": 160},
    {"key": "shift", "title": "Shift Duration", "base_cost": 200, "step_cost": 140},
    {"key": "priority", "title": "Smart Priority", "base_cost": 260, "step_cost": 180},
    {"key": "autosell", "title": "Auto-Sell Cap", "base_cost": 280, "step_cost": 190},
    {"key": "watering", "title": "Smart Watering", "base_cost": 240, "step_cost": 170}
]

def get_bob_upgrade_cost(key, lv=None):
    spec = next((s for s in BOB_UPGRADE_SPECS if s["key"] == key), None)
    if not spec:
        return 9999
    cur_lv = bob_upgrades.get(key, 0) if lv is None else lv
    raw = spec["base_cost"] + cur_lv * spec["step_cost"]
    return raw * 2 if game_mode == "HARDCORE" else raw

def get_bob_cooldown_for_lv(lv):
    return max(15, 40 - lv * 5)

def get_bob_bonus_seconds_for_lv(lv):
    return lv * 15

def get_bob_autosell_cap_for_lv(lv):
    if lv <= 0:
        return None
    return max(2, 12 - (lv - 1) * 2)

def describe_bob_level(key, lv):
    if key == "speed":
        return f"Cooldown: {get_bob_cooldown_for_lv(lv)}t"
    if key == "shift":
        return f"Bonus: +{get_bob_bonus_seconds_for_lv(lv)}s"
    if key == "priority":
        if lv == 0:
            return "Order: Normal"
        if lv == 1:
            return "Order: Quest Harvest"
        if lv == 2:
            return "Order: Quest + [BEST]"
        if lv == 3:
            return "Order: Quest/NPC + [BEST]"
        if lv == 4:
            return "Order: Smart + Cheap/Best"
        return "Order: Full Smart AI"
    if key == "autosell":
        cap = get_bob_autosell_cap_for_lv(lv)
        return "Auto-Sell: OFF" if cap is None else f"Keep <= {cap} (Sell >{cap})"
    if key == "watering":
        if lv == 0:
            return "Water: All Unlocked"
        if lv <= 2:
            return "Water: Crops First"
        if lv <= 4:
            return "Water: Crops + AoE"
        return "Water: Priority + AoE"
    return f"Lv.{lv}"

def get_worker_hire_cost():
    return 650 if game_mode == "NORMAL" else 1500

def get_worker_shift_duration():
    base = WORKER_DURATION if game_mode == "NORMAL" else WORKER_DURATION // 3
    bonus_ticks = get_bob_bonus_seconds_for_lv(bob_upgrades.get("shift", 0)) * 60
    return base + bonus_ticks

BASE_CROPS = {
    'Tomato': {'cost': 15, 'base_reward': 40, 'time': 1200, 'preferred_season': 'Spring', 'ui_color': (255, 235, 235), 'growing_color': (255, 160, 122), 'ready_color': (255, 69, 0)},
    'Potato': {'cost': 30, 'base_reward': 85, 'time': 2100, 'preferred_season': 'Autumn', 'ui_color': (245, 235, 220), 'growing_color': (210, 180, 140), 'ready_color': (160, 82, 45)},
    'Carrot': {'cost': 50, 'base_reward': 150, 'time': 3000, 'preferred_season': 'Spring', 'ui_color': (255, 243, 225), 'growing_color': (255, 200, 100), 'ready_color': (255, 140, 0)},
    'Corn': {'cost': 80, 'base_reward': 260, 'time': 4500, 'preferred_season': 'Summer', 'ui_color': (255, 253, 220), 'growing_color': (240, 230, 140), 'ready_color': (255, 215, 0)},
    'Pumpkin': {'cost': 120, 'base_reward': 420, 'time': 6000, 'preferred_season': 'Autumn', 'ui_color': (255, 240, 220), 'growing_color': (255, 165, 0), 'ready_color': (211, 84, 0)}
}

# 10 Secret Mutant Hybrids (all 10 unordered pairs of the 5 base crops)
MUTATION_RECIPES = {
    frozenset(['Tomato', 'Potato']): {
        'name': 'Pomato Ruby',
        'base_price': 650,
        'growing_color': (205, 95, 115),
        'ready_color': (175, 25, 70)
    },
    frozenset(['Tomato', 'Carrot']): {
        'name': 'Sunburst Berry',
        'base_price': 820,
        'growing_color': (255, 125, 85),
        'ready_color': (235, 55, 25)
    },
    frozenset(['Tomato', 'Corn']): {
        'name': 'Solar Kernel',
        'base_price': 1150,
        'growing_color': (250, 175, 70),
        'ready_color': (240, 120, 10)
    },
    frozenset(['Tomato', 'Pumpkin']): {
        'name': 'Crimson Gourd',
        'base_price': 1550,
        'growing_color': (225, 95, 65),
        'ready_color': (165, 20, 20)
    },
    frozenset(['Potato', 'Carrot']): {
        'name': 'Golden Truffle',
        'base_price': 980,
        'growing_color': (225, 175, 95),
        'ready_color': (195, 130, 25)
    },
    frozenset(['Potato', 'Corn']): {
        'name': 'Butter Yam',
        'base_price': 1320,
        'growing_color': (235, 205, 115),
        'ready_color': (210, 165, 35)
    },
    frozenset(['Potato', 'Pumpkin']): {
        'name': 'Earth Lantern',
        'base_price': 1750,
        'growing_color': (190, 130, 75),
        'ready_color': (135, 70, 20)
    },
    frozenset(['Carrot', 'Corn']): {
        'name': 'Honey Spire',
        'base_price': 1600,
        'growing_color': (255, 210, 95),
        'ready_color': (245, 170, 15)
    },
    frozenset(['Carrot', 'Pumpkin']): {
        'name': 'Amber Crown',
        'base_price': 2100,
        'growing_color': (255, 165, 75),
        'ready_color': (225, 95, 10)
    },
    frozenset(['Corn', 'Pumpkin']): {
        'name': 'Starlight Squash',
        'base_price': 2650,
        'growing_color': (245, 215, 110),
        'ready_color': (220, 175, 20)
    }
}

MUTANT_INFO_BY_NAME = {v['name']: v for v in MUTATION_RECIPES.values()}
MUTANT_NAMES = [v['name'] for v in MUTATION_RECIPES.values()]
discovered_mutations = []

GIANT_CROP_NAMES = [f"Giant {c}" for c in BASE_CROPS.keys()]

CROPS = {}
CROPS_KEYS = []

RECIPES = {
    'Tomato Soup': {
        'ingredients': {'Tomato': 2},
        'base_price': 110,
        'recipe_short': '2 Tomato',
        'fav_season': 'Spring'
    },
    'Roasted Potato': {
        'ingredients': {'Potato': 2},
        'base_price': 220,
        'recipe_short': '2 Potato',
        'fav_season': 'Autumn'
    },
    'Sweet Corn': {
        'ingredients': {'Corn': 2, 'Carrot': 1},
        'base_price': 520,
        'recipe_short': '2 Corn+1 Carrot',
        'fav_season': 'Summer'
    },
    'Pumpkin Pie': {
        'ingredients': {'Pumpkin': 1, 'Potato': 1},
        'base_price': 680,
        'recipe_short': '1 Pumpkin+1 Potato',
        'fav_season': 'Autumn'
    }
}
RECIPE_KEYS = list(RECIPES.keys())
BASE_AND_DISH_KEYS = list(BASE_CROPS.keys()) + RECIPE_KEYS
ALL_SELLABLE_KEYS = BASE_AND_DISH_KEYS + GIANT_CROP_NAMES + MUTANT_NAMES

floating_texts = []
rain_drops = [
    [random.randint(335, 965), random.randint(65, 800), random.uniform(9.0, 14.0)]
    for _ in range(75)
]
season_particles = [
    [random.randint(335, 965), random.randint(65, 800), random.uniform(1.2, 3.0), random.uniform(-0.8, 0.8)]
    for _ in range(36)
]

def add_floating_text(text, x, y, color=(255, 245, 120), life=65):
    floating_texts.append({
        'text': text,
        'x': float(x),
        'y': float(y),
        'color': color,
        'life': life
    })

def grant_gold(amount):
    global player_gold
    if amount <= 0:
        return
    player_gold += amount
    stats['total_gold_earned'] += amount

def apply_game_mode():
    global CROPS, CROPS_KEYS
    CROPS = {}
    for c_name, data in BASE_CROPS.items():
        CROPS[c_name] = data.copy()
        if game_mode == "HARDCORE":
            CROPS[c_name]['time'] = int(data['time'] * 4.0)
            CROPS[c_name]['cost'] = int(data['cost'] * 2.5)
            CROPS[c_name]['base_reward'] = int(data['base_reward'] * 0.9)
    CROPS_KEYS = list(CROPS.keys())

apply_game_mode()

# NPC Quest System
NPC_NAMES = ["Mayor Lewis", "Trader Robin", "Chef Pierre", "Barkeep Gus"]
active_npc_quest = {
    'npc_name': 'Mayor Lewis',
    'dialogue': "Welcome to our village, farmer!",
    'target_type': 'Tomato',
    'is_dish': False,
    'target_count': 3,
    'current_count': 0,
    'reward': 150,
    'completed': False
}

def generate_npc_quest():
    global active_npc_quest
    n_name = random.choice(NPC_NAMES)
    ask_dish = random.random() < 0.45

    if ask_dish:
        dish_name = random.choice(RECIPE_KEYS)
        target_cnt = random.randint(1, 3)
        reward_gold = int(RECIPES[dish_name]['base_price'] * target_cnt * 1.25)
        dialogues = [
            f"Chef's special! Could you prepare {target_cnt} {dish_name}?",
            f"Our banquet needs {target_cnt} {dish_name} tonight!",
            f"I'd pay extra for {target_cnt} freshly cooked {dish_name}!"
        ]
        active_npc_quest = {
            'npc_name': n_name,
            'dialogue': random.choice(dialogues),
            'target_type': dish_name,
            'is_dish': True,
            'target_count': target_cnt,
            'current_count': 0,
            'reward': reward_gold,
            'completed': False
        }
    else:
        c_type = random.choice(CROPS_KEYS)
        target_cnt = random.randint(3, 6)
        reward_gold = target_cnt * 50
        dialogues = [
            f"Hello! I need {target_cnt} {c_type}s for the town festival.",
            f"Hi farmer! Can you supply {target_cnt} {c_type}s for our tavern?",
            f"Greetings! The village market urgently needs {target_cnt} {c_type}s."
        ]
        active_npc_quest = {
            'npc_name': n_name,
            'dialogue': random.choice(dialogues),
            'target_type': c_type,
            'is_dish': False,
            'target_count': target_cnt,
            'current_count': 0,
            'reward': reward_gold,
            'completed': False
        }

# Stats & Categorized Achievements
stats = {
    'total_planted': 0,
    'total_harvested': 0,
    'total_cooked': 0,
    'total_gold_earned': 0,
    'water_count': 0,
    'quests_completed': 0,
    'seasons_passed': 0,
    'giants_grown': 0
}

ACHIEVEMENT_CATEGORIES = ["Farming", "Cooking", "Economy", "Journey"]
selected_ach_category = None

ACHIEVEMENTS = {
    'ach_1': {'name': 'Novice Planter', 'desc': 'Plant 5 crops', 'category': 'Farming', 'target': 5, 'type': 'planted', 'reward': 50, 'unlocked': False},
    'ach_2': {'name': 'Green Thumb', 'desc': 'Harvest 10 crops', 'category': 'Farming', 'target': 10, 'type': 'harvested', 'reward': 100, 'unlocked': False},
    'ach_3': {'name': 'Master Harvester', 'desc': 'Harvest 30 crops', 'category': 'Farming', 'target': 30, 'type': 'harvested', 'reward': 300, 'unlocked': False},
    'ach_6': {'name': 'Landlord', 'desc': 'Unlock all 24 plots', 'category': 'Farming', 'target': 24, 'type': 'plots', 'reward': 400, 'unlocked': False},
    'ach_13': {'name': 'Mutant Botanist', 'desc': 'Discover 5 different mutant crops', 'category': 'Farming', 'target': 5, 'type': 'mutations', 'reward': 500, 'unlocked': False},
    'ach_14': {'name': 'Genetic Master', 'desc': 'Discover all 10 mutant crops', 'category': 'Farming', 'target': 10, 'type': 'mutations', 'reward': 1500, 'unlocked': False},
    'ach_11': {'name': 'Home Cook', 'desc': 'Cook 3 dishes', 'category': 'Cooking', 'target': 3, 'type': 'cooked', 'reward': 150, 'unlocked': False},
    'ach_12': {'name': 'Master Chef', 'desc': 'Cook 10 dishes', 'category': 'Cooking', 'target': 10, 'type': 'cooked', 'reward': 400, 'unlocked': False},
    'ach_4': {'name': 'Wealthy Farmer', 'desc': 'Reach 500 Gold', 'category': 'Economy', 'target': 500, 'type': 'gold', 'reward': 150, 'unlocked': False},
    'ach_5': {'name': 'Millionaire', 'desc': 'Reach 2000 Gold', 'category': 'Economy', 'target': 2000, 'type': 'gold', 'reward': 600, 'unlocked': False},
    'ach_9': {'name': 'Shopaholic', 'desc': 'Buy all 2 upgrades', 'category': 'Economy', 'target': 2, 'type': 'upgrades', 'reward': 200, 'unlocked': False},
    'ach_7': {'name': 'Water Master', 'desc': 'Water plants 25 times', 'category': 'Journey', 'target': 25, 'type': 'water', 'reward': 120, 'unlocked': False},
    'ach_8': {'name': 'Quest Runner', 'desc': 'Complete 5 Quests', 'category': 'Journey', 'target': 5, 'type': 'quests', 'reward': 250, 'unlocked': False},
    'ach_10': {'name': 'Season Survivor', 'desc': 'Witness 4 season changes', 'category': 'Journey', 'target': 4, 'type': 'seasons', 'reward': 500, 'unlocked': False}
}

def get_completed_achievements_count():
    return sum(1 for ach in ACHIEVEMENTS.values() if ach['unlocked'])

def are_all_upgrades_bought():
    bob_maxed = all(bob_upgrades.get(spec["key"], 0) >= MAX_BOB_LEVEL for spec in BOB_UPGRADE_SPECS)
    return has_big_water_can and has_fertilizer and bob_maxed

def is_game_complete_ready():
    all_ach = get_completed_achievements_count() == len(ACHIEVEMENTS)
    all_plots = all(p['unlocked'] for p in plots)
    return all_ach and all_plots and are_all_upgrades_bought()

# Random Events
current_event = "None"
event_timer = 0
EVENT_DURATION = 1800
event_notification = "Welcome to your farm!"
notification_timer = 300

def trigger_random_event():
    global current_event, event_timer, event_notification, notification_timer
    events_list = ["None", "Golden Sunrise", "Traveling Merchant", "Pest Attack", "Heatwave", "Lucky Wind"]
    weights_list = [80, 4, 4, 4, 4, 4]

    current_event = random.choices(events_list, weights=weights_list, k=1)[0]
    event_timer = 0

    if current_event == "None":
        notification_timer = 0
    elif current_event == "Golden Sunrise":
        event_notification = "EVENT: Golden Sunrise! Crops grow 2x faster!"
        notification_timer = 360
    elif current_event == "Traveling Merchant":
        event_notification = "EVENT: Traveling Merchant is HERE! Market sell prices are x2!"
        notification_timer = 360
    elif current_event == "Pest Attack":
        event_notification = "EVENT: Pest Attack! Soil is drying out quickly."
        notification_timer = 360
    elif current_event == "Heatwave":
        event_notification = "EVENT: Heatwave! Crops need extra watering."
        notification_timer = 360
    elif current_event == "Lucky Wind":
        bonus = random.randint(50, 150)
        grant_gold(bonus)
        play_sfx("coin")
        event_notification = f"EVENT: Lucky Wind! Found +{bonus}G bonus!"
        notification_timer = 360
        add_floating_text(f"+{bonus}G", SCREEN_WIDTH // 2, 125, (255, 225, 40), 80)

selected_crop = 'Tomato'
selected_tool = 'Plant'

def _init_inventory_and_prices():
    inv = {k: 0 for k in ALL_SELLABLE_KEYS}
    prices = {}
    for c, d in BASE_CROPS.items():
        prices[c] = d['base_reward']
        prices[f"Giant {c}"] = d['base_reward'] * 12
    for dish, r in RECIPES.items():
        prices[dish] = r['base_price']
    for m in MUTATION_RECIPES.values():
        prices[m['name']] = m['base_price']
    trends = {k: "FLAT" for k in ALL_SELLABLE_KEYS}
    return inv, prices, trends

inventory, market_prices, market_trends = _init_inventory_and_prices()
market_timer = 0
MARKET_DURATION = 1200

def get_crop_visual_and_time(crop_type):
    if crop_type in CROPS:
        return CROPS[crop_type]['time'], CROPS[crop_type]['growing_color'], CROPS[crop_type]['ready_color'], CROPS[crop_type]['preferred_season']
    if crop_type.startswith("Giant "):
        base_name = crop_type.replace("Giant ", "", 1)
        b_info = CROPS.get(base_name, CROPS['Tomato'])
        return int(b_info['time'] * 1.4), b_info['growing_color'], b_info['ready_color'], b_info['preferred_season']
    if crop_type in MUTANT_INFO_BY_NAME:
        m_info = MUTANT_INFO_BY_NAME[crop_type]
        base_t = 3600 if game_mode == "NORMAL" else 14400
        return base_t, m_info['growing_color'], m_info['ready_color'], None
    return 1800, (180, 220, 140), (100, 200, 80), None

def get_season_weather_multiplier(item_name, season, weather):
    mult = 1.0
    if item_name in RECIPES:
        fav_s = RECIPES[item_name].get('fav_season')
        if fav_s == season:
            mult *= 1.25
        elif season == "Winter":
            mult *= 1.15
    elif item_name in CROPS:
        if CROPS[item_name]['preferred_season'] == season:
            mult *= 1.2
    elif item_name.startswith("Giant "):
        base_c = item_name.replace("Giant ", "", 1)
        if base_c in CROPS and CROPS[base_c]['preferred_season'] == season:
            mult *= 1.25
    elif item_name in MUTANT_INFO_BY_NAME:
        mult *= 1.15

    if weather == "Rainy":
        mult *= 1.1 if item_name in RECIPES else 0.95
    elif weather == "Drought":
        mult *= 1.15 if item_name in CROPS else 1.05
    return mult

def get_dynamic_sell_price(item_name):
    season = SEASONS[current_season_idx]
    sw_mult = get_season_weather_multiplier(item_name, season, current_weather)
    merchant_mult = 2.0 if current_event == "Traveling Merchant" else 1.0
    return max(1, int(market_prices[item_name] * sw_mult * merchant_mult))

def get_visible_market_items():
    visible = list(BASE_AND_DISH_KEYS)
    for g_name in GIANT_CROP_NAMES:
        if inventory.get(g_name, 0) > 0:
            visible.append(g_name)
    for m_name in MUTANT_NAMES:
        if inventory.get(m_name, 0) > 0 or m_name in discovered_mutations:
            visible.append(m_name)
    return visible

def can_cook(dish_name):
    recipe = RECIPES.get(dish_name)
    if not recipe:
        return False
    for ing, qty in recipe['ingredients'].items():
        if inventory.get(ing, 0) < qty:
            return False
    return True

def cook_dish(dish_name, btn_center=(600, 620)):
    global event_notification, notification_timer, active_npc_quest
    if not can_cook(dish_name):
        return False
    recipe = RECIPES[dish_name]
    for ing, qty in recipe['ingredients'].items():
        inventory[ing] -= qty
    inventory[dish_name] = inventory.get(dish_name, 0) + 1
    stats['total_cooked'] += 1
    play_sfx("cook")
    event_notification = f"Cooked {dish_name}! Ready to sell at Market."
    notification_timer = 210
    add_floating_text("Cooked!", btn_center[0], btn_center[1] - 12, (80, 240, 120), 65)

    if not active_npc_quest['completed'] and active_npc_quest.get('is_dish') and active_npc_quest['target_type'] == dish_name:
        if inventory[dish_name] > 0:
            inventory[dish_name] -= 1
            active_npc_quest['current_count'] += 1
            if active_npc_quest['current_count'] >= active_npc_quest['target_count']:
                active_npc_quest['completed'] = True
                grant_gold(active_npc_quest['reward'])
                stats['quests_completed'] += 1
                play_sfx("coin")
                event_notification = f"NPC Dish Quest Done! +{active_npc_quest['reward']}G"
                notification_timer = 300
                add_floating_text(f"+{active_npc_quest['reward']}G", 175, 620, (255, 220, 50), 80)
                generate_npc_quest()
    return True

def sell_item(item_name, pos=(175, 320), sell_all=False):
    qty = inventory.get(item_name, 0)
    if qty <= 0:
        return
    count_to_sell = qty if sell_all else 1
    unit_price = get_dynamic_sell_price(item_name)
    total_earned = unit_price * count_to_sell
    inventory[item_name] -= count_to_sell
    grant_gold(total_earned)
    play_sfx("coin")
    label = f"+{total_earned}G (x{count_to_sell})" if sell_all and count_to_sell > 1 else f"+{total_earned}G"
    add_floating_text(label, pos[0], pos[1], (255, 225, 50), 65)

def collect_harvest(plot, source_label="+1"):
    c_type = plot['crop_type']
    if not c_type:
        return
    cx, cy = plot['rect'].centerx, plot['rect'].centery
    inventory[c_type] = inventory.get(c_type, 0) + 1
    stats['total_harvested'] += 1
    play_sfx("harvest")
    add_floating_text(f"{source_label} {c_type}", cx, cy - 10, (140, 255, 140), 60)

    if c_type in MUTANT_INFO_BY_NAME and c_type not in discovered_mutations:
        discovered_mutations.append(c_type)

    if not quest_progress['completed'] and quest_progress['target_type'] == c_type:
        quest_progress['current_count'] += 1
        if quest_progress['current_count'] >= quest_progress['target_count']:
            quest_progress['completed'] = True
            grant_gold(quest_progress['reward'])
            quest_progress['timer'] = 0
            stats['quests_completed'] += 1
            add_floating_text(f"+{quest_progress['reward']}G Quest!", cx, cy - 26, (255, 235, 60), 75)

    if not active_npc_quest['completed'] and not active_npc_quest.get('is_dish') and active_npc_quest['target_type'] == c_type:
        active_npc_quest['current_count'] += 1
        if active_npc_quest['current_count'] >= active_npc_quest['target_count']:
            active_npc_quest['completed'] = True
            grant_gold(active_npc_quest['reward'])
            stats['quests_completed'] += 1
            add_floating_text(f"+{active_npc_quest['reward']}G NPC!", cx, cy - 26, (255, 220, 50), 80)
            generate_npc_quest()

    plot['state'] = 0
    plot['crop_type'] = None
    plot['timer'] = 0.0
    plot['watered'] = False
    plot['is_giant'] = False
    plot['is_mutant'] = False
    plot['hybrid_checked'] = False

def choose_bob_crop_to_plant():
    prio_lv = bob_upgrades.get("priority", 0)
    cur_season = SEASONS[current_season_idx]
    if prio_lv >= 2:
        best_crops = [c for c in CROPS_KEYS if CROPS[c]['preferred_season'] == cur_season and player_gold >= CROPS[c]['cost']]
        if best_crops:
            if prio_lv >= 4:
                return min(best_crops, key=lambda c: CROPS[c]['cost'])
            return best_crops[0]
    if player_gold >= CROPS[selected_crop]['cost']:
        return selected_crop
    if prio_lv >= 4:
        affordable = [c for c in CROPS_KEYS if player_gold >= CROPS[c]['cost']]
        if affordable:
            return min(affordable, key=lambda c: CROPS[c]['cost'])
    return None

def choose_bob_ready_plot():
    prio_lv = bob_upgrades.get("priority", 0)
    ready_plots = [p for p in plots if p['unlocked'] and p['state'] == 2 and p['crop_type']]
    if not ready_plots:
        return None
    if prio_lv >= 1:
        wanted = set()
        if not quest_progress['completed']:
            wanted.add(quest_progress['target_type'])
        if prio_lv >= 3 and not active_npc_quest['completed'] and not active_npc_quest.get('is_dish'):
            wanted.add(active_npc_quest['target_type'])
        for p in ready_plots:
            if p['crop_type'] in wanted:
                return p
    return ready_plots[0]

def run_bob_smart_watering():
    w_lv = bob_upgrades.get("watering", 0)
    if w_lv <= 0:
        for p in plots:
            if p['unlocked'] and not p['watered']:
                p['watered'] = True
                stats['water_count'] += 1
        return

    growing_unwatered = [p for p in plots if p['unlocked'] and p['state'] == 1 and not p['watered']]
    target_list = growing_unwatered if growing_unwatered else [p for p in plots if p['unlocked'] and not p['watered']]
    if not target_list:
        return

    target = target_list[0]
    if not target['watered']:
        target['watered'] = True
        stats['water_count'] += 1

    if w_lv >= 3 and target['state'] == 1:
        r, c = target['row'], target['col']
        for p in plots:
            if p['unlocked'] and not p['watered'] and abs(p['row'] - r) <= 1 and abs(p['col'] - c) <= 1:
                p['watered'] = True
                stats['water_count'] += 1

def run_bob_autosell():
    cap = get_bob_autosell_cap_for_lv(bob_upgrades.get("autosell", 0))
    if cap is None:
        return
    for c_name in CROPS_KEYS:
        cur_qty = inventory.get(c_name, 0)
        if cur_qty > cap:
            surplus = cur_qty - cap
            unit_p = get_dynamic_sell_price(c_name)
            earned = surplus * unit_p
            inventory[c_name] = cap
            grant_gold(earned)
            add_floating_text(f"Bob Sold +{earned}G", 175, 340, (255, 225, 70), 65)
            break

def plant_base_crop_on_plot(plot, crop_name, seed_price, text_prefix="-"):
    global player_gold
    player_gold -= seed_price
    plot['state'] = 1
    plot['crop_type'] = crop_name
    plot['timer'] = 0.0
    plot['watered'] = (current_weather == "Rainy")
    plot['is_giant'] = False
    plot['is_mutant'] = False
    plot['hybrid_checked'] = False
    stats['total_planted'] += 1
    add_floating_text(f"{text_prefix}{seed_price}G", plot['rect'].centerx, plot['rect'].centery - 10, (255, 190, 120), 50)
    evaluate_3x3_formations()

def update_helper_bob():
    global has_worker, worker_timer, bob_action_cooldown
    if not has_worker:
        return

    worker_timer -= 1
    if bob_upgrades.get("watering", 0) == 0:
        for p in plots:
            if p['unlocked'] and not p['watered']:
                p['watered'] = True
                stats['water_count'] += 1

    if bob_action_cooldown > 0:
        bob_action_cooldown -= 1
    else:
        act_cd = get_bob_cooldown_for_lv(bob_upgrades.get("speed", 0))
        if bob_upgrades.get("watering", 0) > 0:
            unwatered_growing = [p for p in plots if p['unlocked'] and p['state'] == 1 and not p['watered']]
            if unwatered_growing:
                run_bob_smart_watering()
                bob_action_cooldown = max(12, act_cd // 2)
            else:
                ready_p = choose_bob_ready_plot()
                if ready_p is not None:
                    collect_harvest(ready_p, "Bob +1")
                    run_bob_autosell()
                    bob_action_cooldown = act_cd
                else:
                    crop_to_plant = choose_bob_crop_to_plant()
                    if crop_to_plant is not None:
                        for p in plots:
                            if p['unlocked'] and p['state'] == 0:
                                plant_base_crop_on_plot(p, crop_to_plant, CROPS[crop_to_plant]['cost'], "Bob -")
                                bob_action_cooldown = act_cd
                                break
                    else:
                        run_bob_autosell()
                        bob_action_cooldown = act_cd
        else:
            ready_p = choose_bob_ready_plot()
            if ready_p is not None:
                collect_harvest(ready_p, "Bob +1")
                run_bob_autosell()
                bob_action_cooldown = act_cd
            else:
                crop_to_plant = choose_bob_crop_to_plant()
                if crop_to_plant is not None:
                    for p in plots:
                        if p['unlocked'] and p['state'] == 0:
                            plant_base_crop_on_plot(p, crop_to_plant, CROPS[crop_to_plant]['cost'], "Bob -")
                            bob_action_cooldown = act_cd
                            break
                else:
                    run_bob_autosell()
                    bob_action_cooldown = act_cd

    if worker_timer <= 0:
        has_worker = False
        add_floating_text("Bob left", 175, 540, (255, 140, 120), 70)

def generate_new_quest():
    c_type = random.choice(CROPS_KEYS)
    target_cnt = random.randint(2, 5)
    reward_gold = target_cnt * (35 if game_mode == "NORMAL" else 20)
    return {
        'description': f"Harvest {target_cnt} {c_type}s",
        'target_type': c_type,
        'target_count': target_cnt,
        'current_count': 0,
        'reward': reward_gold,
        'completed': False,
        'timer': 0
    }

quest_progress = generate_new_quest()
generate_npc_quest()

GRID_ROWS = 4
GRID_COLS = 6
BOX_SIZE = 72
BOX_MARGIN = 9
start_x = 346
start_y = 128

plots = []
for row in range(GRID_ROWS):
    for col in range(GRID_COLS):
        bx = start_x + col * (BOX_SIZE + BOX_MARGIN)
        by = start_y + row * (BOX_SIZE + BOX_MARGIN)
        is_unlocked = (row < 3 and col < 3)
        base_cost = 100 + (row * GRID_COLS + col) * 50
        unlock_cost = base_cost if game_mode == "NORMAL" else base_cost * 3

        plots.append({
            'row': row,
            'col': col,
            'rect': pygame.Rect(bx, by, BOX_SIZE, BOX_SIZE),
            'unlocked': is_unlocked,
            'unlock_cost': unlock_cost,
            'state': 0,
            'crop_type': None,
            'timer': 0.0,
            'watered': False,
            'is_giant': False,
            'is_mutant': False,
            'hybrid_checked': False
        })

def get_plot_at(r, c):
    if 0 <= r < GRID_ROWS and 0 <= c < GRID_COLS:
        return plots[r * GRID_COLS + c]
    return None

def evaluate_3x3_formations():
    global event_notification, notification_timer
    for top_r in range(GRID_ROWS - 2):
        for left_c in range(GRID_COLS - 2):
            block = []
            valid = True
            for dr in range(3):
                for dc in range(3):
                    p = get_plot_at(top_r + dr, left_c + dc)
                    if (
                        p is None
                        or not p['unlocked']
                        or p['state'] != 1
                        or p['crop_type'] not in BASE_CROPS
                        or p.get('is_giant')
                        or p.get('is_mutant')
                        or p.get('hybrid_checked')
                    ):
                        valid = False
                        break
                    block.append(p)
                if not valid:
                    break
            if not valid:
                continue

            counts = {}
            for p in block:
                ct = p['crop_type']
                counts[ct] = counts.get(ct, 0) + 1

            center_plot = get_plot_at(top_r + 1, left_c + 1)
            avg_timer = sum(p['timer'] for p in block) / 9.0
            any_watered = any(p['watered'] for p in block) or (current_weather == "Rainy")

            if len(counts) == 1:
                only_crop = next(iter(counts.keys()))
                giant_name = f"Giant {only_crop}"
                for p in block:
                    if p is not center_plot:
                        p['state'] = 0
                        p['crop_type'] = None
                        p['timer'] = 0.0
                        p['watered'] = False
                        p['is_giant'] = False
                        p['is_mutant'] = False
                        p['hybrid_checked'] = False
                center_plot['state'] = 1
                center_plot['crop_type'] = giant_name
                center_plot['timer'] = avg_timer * 0.5
                center_plot['watered'] = any_watered
                center_plot['is_giant'] = True
                center_plot['is_mutant'] = False
                center_plot['hybrid_checked'] = True
                stats['giants_grown'] += 1
                play_sfx("mutate")
                add_floating_text(f"{giant_name}!", center_plot['rect'].centerx, center_plot['rect'].centery - 15, (255, 225, 60), 95)
                event_notification = f"3x3 FUSION! {giant_name} formed on your field!"
                notification_timer = 260
                return

            if len(counts) == 2:
                pair_keys = list(counts.keys())
                min_cnt = min(counts.values())
                if min_cnt in (3, 4):
                    pair_set = frozenset(pair_keys)
                    mut_spec = MUTATION_RECIPES.get(pair_set)
                    if mut_spec:
                        mut_name = mut_spec['name']
                        is_new_discovery = mut_name not in discovered_mutations
                        if is_new_discovery:
                            discovered_mutations.append(mut_name)
                        for p in block:
                            if p is not center_plot:
                                p['state'] = 0
                                p['crop_type'] = None
                                p['timer'] = 0.0
                                p['watered'] = False
                                p['is_giant'] = False
                                p['is_mutant'] = False
                                p['hybrid_checked'] = False
                        center_plot['state'] = 1
                        center_plot['crop_type'] = mut_name
                        center_plot['timer'] = 0.0
                        center_plot['watered'] = any_watered
                        center_plot['is_giant'] = False
                        center_plot['is_mutant'] = True
                        center_plot['hybrid_checked'] = True
                        play_sfx("mutate")
                        tag_txt = f"NEW MUTANT: {mut_name}!" if is_new_discovery else f"MUTANT: {mut_name}!"
                        add_floating_text(tag_txt, center_plot['rect'].centerx, center_plot['rect'].centery - 15, (235, 135, 255), 105)
                        event_notification = f"3x3 HYBRID! Discovered {mut_name} ({len(discovered_mutations)}/10)!" if is_new_discovery else f"3x3 HYBRID! {mut_name} sprouted!"
                        notification_timer = 300
                        return

            for p in block:
                p['hybrid_checked'] = True

def reset_plots_costs():
    for plot in plots:
        row, col = plot['row'], plot['col']
        base_cost = 100 + (row * GRID_COLS + col) * 50
        plot['unlock_cost'] = base_cost if game_mode == "NORMAL" else base_cost * 3

def load_game():
    global player_gold, inventory, plots, quest_progress, active_npc_quest, has_big_water_can, has_fertilizer, has_worker, worker_timer, bob_upgrades, coming_soon_triggered, discovered_mutations, market_prices, market_trends, stats, ACHIEVEMENTS, event_notification, notification_timer, game_mode
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, 'r') as f:
                data = json.load(f)
                game_mode = data.get("game_mode", "NORMAL")
                apply_game_mode()
                reset_plots_costs()

                player_gold = data.get("gold", 200 if game_mode == "NORMAL" else 80)

                saved_inv = data.get("inventory", {})
                for k in inventory:
                    inventory[k] = saved_inv.get(k, 0)

                saved_market = data.get("market_prices", {})
                for k in market_prices:
                    market_prices[k] = saved_market.get(k, market_prices[k])
                saved_trends = data.get("market_trends", {})
                for k in market_trends:
                    market_trends[k] = saved_trends.get(k, "FLAT")

                has_big_water_can = data.get("has_big_water_can", False)
                has_fertilizer = data.get("has_fertilizer", False)
                has_worker = data.get("has_worker", False)
                worker_timer = data.get("worker_timer", 0)
                coming_soon_triggered = data.get("coming_soon_triggered", False)
                discovered_mutations = [m for m in data.get("discovered_mutations", []) if m in MUTANT_INFO_BY_NAME]
                saved_bob_up = data.get("bob_upgrades", {})
                for k in bob_upgrades:
                    bob_upgrades[k] = max(0, min(MAX_BOB_LEVEL, int(saved_bob_up.get(k, 0))))

                saved_stats = data.get("stats", {})
                for k in stats:
                    stats[k] = saved_stats.get(k, 0)

                saved_ach = data.get("achievements", {})
                for k in ACHIEVEMENTS:
                    if k in saved_ach:
                        ACHIEVEMENTS[k]['unlocked'] = saved_ach[k].get('unlocked', False)

                saved_quest = data.get("quest", None)
                if saved_quest:
                    for key in ('description', 'target_type', 'target_count', 'current_count', 'reward', 'completed'):
                        if key in saved_quest:
                            quest_progress[key] = saved_quest[key]

                saved_npc = data.get("npc_quest", None)
                if saved_npc:
                    for key in ('npc_name', 'dialogue', 'target_type', 'is_dish', 'target_count', 'current_count', 'reward', 'completed'):
                        if key in saved_npc:
                            active_npc_quest[key] = saved_npc[key]

                saved_plots = data.get("plots", [])
                for i, p_data in enumerate(saved_plots):
                    if i < len(plots):
                        plots[i]['unlocked'] = p_data.get('unlocked', plots[i]['unlocked'])
                        plots[i]['state'] = p_data.get('state', 0)
                        plots[i]['crop_type'] = p_data.get('crop_type', None)
                        plots[i]['timer'] = float(p_data.get('timer', 0.0))
                        plots[i]['watered'] = p_data.get('watered', False)
                        plots[i]['is_giant'] = p_data.get('is_giant', False)
                        plots[i]['is_mutant'] = p_data.get('is_mutant', False)
                        plots[i]['hybrid_checked'] = p_data.get('hybrid_checked', False)

            play_sfx("click")
            event_notification = f"Game Loaded ({game_mode})!"
            notification_timer = 240
        except Exception as e:
            event_notification = "Error Loading Game!"
            notification_timer = 240
            print("Error loading save file:", e)

def save_game():
    global event_notification, notification_timer
    data = {
        "game_mode": game_mode,
        "gold": player_gold,
        "inventory": inventory,
        "market_prices": market_prices,
        "market_trends": market_trends,
        "quest": quest_progress,
        "npc_quest": active_npc_quest,
        "has_big_water_can": has_big_water_can,
        "has_fertilizer": has_fertilizer,
        "has_worker": has_worker,
        "worker_timer": worker_timer,
        "coming_soon_triggered": coming_soon_triggered,
        "discovered_mutations": discovered_mutations,
        "bob_upgrades": bob_upgrades,
        "stats": stats,
        "achievements": ACHIEVEMENTS,
        "plots": [
            {
                "unlocked": p['unlocked'],
                "state": p['state'],
                "crop_type": p['crop_type'],
                "timer": p['timer'],
                "watered": p['watered'],
                "is_giant": p.get('is_giant', False),
                "is_mutant": p.get('is_mutant', False),
                "hybrid_checked": p.get('hybrid_checked', False)
            }
            for p in plots
        ]
    }
    try:
        with open(SAVE_FILE, 'w') as f:
            json.dump(data, f)
        play_sfx("click")
        event_notification = "Game Saved Successfully!"
        notification_timer = 240
    except Exception as e:
        event_notification = "Error Saving Game!"
        notification_timer = 240
        print("Error saving game:", e)

def reset_current_run(keep_mode=True):
    global player_gold, has_big_water_can, has_fertilizer, has_worker, worker_timer, bob_action_cooldown, bob_upgrades, coming_soon_triggered, discovered_mutations
    global day_time_counter, season_timer, current_season_idx, weather_timer, current_weather
    global current_event, event_timer, quest_progress, selected_ach_category, transition_banner_timer
    apply_game_mode()
    reset_plots_costs()
    player_gold = 200 if game_mode == "NORMAL" else 80
    has_big_water_can = False
    has_fertilizer = False
    has_worker = False
    worker_timer = 0
    bob_action_cooldown = 0
    coming_soon_triggered = False
    discovered_mutations = []
    transition_banner_timer = 0
    for k in bob_upgrades:
        bob_upgrades[k] = 0
    day_time_counter = 0
    season_timer = 0
    current_season_idx = 0
    weather_timer = 0
    current_weather = "Sunny"
    current_event = "None"
    event_timer = 0
    selected_ach_category = None
    for k in market_trends:
        market_trends[k] = "FLAT"
    for k in inventory:
        inventory[k] = 0
    for k in stats:
        stats[k] = 0
    for ach in ACHIEVEMENTS.values():
        ach['unlocked'] = False
    for p in plots:
        p['unlocked'] = (p['row'] < 3 and p['col'] < 3)
        p['state'] = 0
        p['crop_type'] = None
        p['timer'] = 0.0
        p['watered'] = False
        p['is_giant'] = False
        p['is_mutant'] = False
        p['hybrid_checked'] = False
    quest_progress = generate_new_quest()
    generate_npc_quest()
    play_sfx("click")
    add_floating_text("Farm Reset!", SCREEN_WIDTH // 2, 125, (255, 225, 90), 75)

def start_new_game(mode):
    global game_mode, game_state
    game_mode = mode
    reset_current_run(keep_mode=True)
    game_state = "PLAYING"

def update_world_and_crops():
    global day_time_counter, is_night, season_timer, current_season_idx
    global weather_timer, current_weather, event_timer, notification_timer
    global market_timer, quest_progress, coming_soon_triggered, selected_ach_category, transition_banner_timer

    day_time_counter = (day_time_counter + 1) % DAY_DURATION
    is_night = (day_time_counter >= 1800 or day_time_counter < 600)

    season_timer += 1
    if season_timer >= SEASON_DURATION:
        season_timer = 0
        current_season_idx = (current_season_idx + 1) % len(SEASONS)
        stats['seasons_passed'] += 1
        new_s = SEASONS[current_season_idx]
        s_hints = {
            "Spring": "Tomato & Carrot grow 2x faster!",
            "Summer": "Corn grows 2x faster & warm sunshine!",
            "Autumn": "Potato & Pumpkin grow 2x faster!",
            "Winter": "Snowfall! Crops grow slower, Dishes sell higher!"
        }
        s_cols = {
            "Spring": (175, 250, 185),
            "Summer": (255, 230, 120),
            "Autumn": (255, 195, 130),
            "Winter": (195, 235, 255)
        }
        show_transition_banner(f"SEASON CHANGED: {new_s.upper()}", s_hints.get(new_s, ""), s_cols.get(new_s, (255, 240, 160)), 240)

    current_season = SEASONS[current_season_idx]

    weather_timer += 1
    if weather_timer >= WEATHER_DURATION:
        weather_timer = 0
        prev_w = current_weather
        current_weather = random.choices(["Sunny", "Rainy", "Drought"], weights=[60, 25, 15], k=1)[0]
        if current_weather != prev_w:
            w_hints = {
                "Sunny": "Clear skies & bright sunbeams!",
                "Rainy": "Continuous rain keeps all plots watered & 2x growth!",
                "Drought": "Scorching heat! Growth slowed to 0.5x."
            }
            w_cols = {
                "Sunny": (255, 235, 110),
                "Rainy": (145, 215, 255),
                "Drought": (255, 155, 95)
            }
            show_transition_banner(f"WEATHER: {current_weather.upper()}", w_hints.get(current_weather, ""), w_cols.get(current_weather, (255, 240, 160)), 200)

    if transition_banner_timer > 0:
        transition_banner_timer -= 1

    if current_weather == "Rainy":
        for p in plots:
            if p['unlocked']:
                p['watered'] = True
        for drop in rain_drops:
            drop[0] -= drop[1] * 0.25
            drop[1] += drop[2]
            if drop[1] > 805 or drop[0] < 335:
                drop[0] = random.randint(345, 965)
                drop[1] = random.randint(65, 115)

    for sp in season_particles:
        sp[0] += sp[3]
        sp[1] += sp[2]
        if sp[1] > 805 or sp[0] < 335 or sp[0] > 965:
            sp[0] = random.randint(345, 965)
            sp[1] = random.randint(65, 105)

    event_timer += 1
    if event_timer >= EVENT_DURATION:
        trigger_random_event()

    if notification_timer > 0:
        notification_timer -= 1

    update_helper_bob()

    market_timer += 1
    if market_timer >= MARKET_DURATION:
        market_timer = 0
        for c in CROPS:
            old_p = market_prices[c]
            new_p = int(CROPS[c]['base_reward'] * random.uniform(0.7, 1.5))
            market_prices[c] = new_p
            market_trends[c] = "UP" if new_p > old_p else ("DOWN" if new_p < old_p else "FLAT")
            g_key = f"Giant {c}"
            market_prices[g_key] = new_p * 12
            market_trends[g_key] = market_trends[c]
        for dish_name, r_info in RECIPES.items():
            old_p = market_prices[dish_name]
            new_p = int(r_info['base_price'] * random.uniform(0.8, 1.4))
            market_prices[dish_name] = new_p
            market_trends[dish_name] = "UP" if new_p > old_p else ("DOWN" if new_p < old_p else "FLAT")
        for m_spec in MUTATION_RECIPES.values():
            m_name = m_spec['name']
            old_p = market_prices[m_name]
            new_p = int(m_spec['base_price'] * random.uniform(0.85, 1.45))
            market_prices[m_name] = new_p
            market_trends[m_name] = "UP" if new_p > old_p else ("DOWN" if new_p < old_p else "FLAT")

    if quest_progress['completed']:
        quest_progress['timer'] += 1
        if quest_progress['timer'] >= 180:
            quest_progress = generate_new_quest()

    upgrades_owned = (1 if has_big_water_can else 0) + (1 if has_fertilizer else 0)
    unlocked_plots_cnt = sum(1 for p in plots if p['unlocked'])

    for ach in ACHIEVEMENTS.values():
        if ach['unlocked']:
            continue
        progress_map = {
            'planted': stats['total_planted'],
            'harvested': stats['total_harvested'],
            'cooked': stats['total_cooked'],
            'gold': max(player_gold, stats['total_gold_earned']),
            'plots': unlocked_plots_cnt,
            'water': stats['water_count'],
            'quests': stats['quests_completed'],
            'upgrades': upgrades_owned,
            'seasons': stats['seasons_passed'],
            'mutations': len(discovered_mutations)
        }
        if progress_map.get(ach['type'], 0) >= ach['target']:
            ach['unlocked'] = True
            grant_gold(ach['reward'])
            play_sfx("achievement")
            add_floating_text(f"+{ach['reward']}G Ach!", 1110, 175, (255, 225, 50), 85)

    if not coming_soon_triggered and is_game_complete_ready():
        coming_soon_triggered = True
        selected_ach_category = "ComingSoon"
        play_sfx("achievement")

    season_mult = 1.3 if current_season == "Summer" else (0.5 if current_season == "Winter" else 1.0)
    fertilizer_mult = 1.5 if has_fertilizer else 1.0
    event_speed_mult = 2.0 if current_event == "Golden Sunrise" else (0.7 if current_event == "Heatwave" else 1.0)

    for plot in plots:
        if plot['state'] == 1 and plot['crop_type']:
            if current_event == "Pest Attack" and current_weather != "Rainy" and random.random() < 0.002:
                plot['watered'] = False

            if plot['watered']:
                c_time, _, _, pref_s = get_crop_visual_and_time(plot['crop_type'])
                pref_bonus = 2.0 if pref_s == current_season else 1.0
                mult = season_mult * fertilizer_mult * pref_bonus * event_speed_mult
                if current_weather == "Rainy":
                    mult *= 2.0
                elif current_weather == "Drought":
                    mult *= 0.5
                if is_night:
                    mult *= 0.7
                plot['timer'] += mult

                if plot['timer'] >= c_time:
                    plot['state'] = 2

    for ft in floating_texts[:]:
        ft['y'] -= 0.75
        ft['life'] -= 1
        if ft['life'] <= 0:
            floating_texts.remove(ft)

def handle_keydown(key):
    global selected_tool, selected_crop, selected_ach_category, sfx_enabled, hide_kitchen_panel, hide_right_panel
    if game_state != "PLAYING":
        return
    if key == pygame.K_ESCAPE:
        if selected_ach_category is not None:
            selected_ach_category = None
            play_sfx("click")
    elif key == pygame.K_h:
        selected_ach_category = None if selected_ach_category == "Guide" else "Guide"
        play_sfx("click")
    elif key == pygame.K_k:
        hide_kitchen_panel = not hide_kitchen_panel
        play_sfx("click")
    elif key == pygame.K_r:
        hide_right_panel = not hide_right_panel
        play_sfx("click")
    elif key == pygame.K_1 and len(CROPS_KEYS) >= 1:
        selected_crop = CROPS_KEYS[0]
        selected_tool = 'Plant'
        play_sfx("click")
    elif key == pygame.K_2 and len(CROPS_KEYS) >= 2:
        selected_crop = CROPS_KEYS[1]
        selected_tool = 'Plant'
        play_sfx("click")
    elif key == pygame.K_3 and len(CROPS_KEYS) >= 3:
        selected_crop = CROPS_KEYS[2]
        selected_tool = 'Plant'
        play_sfx("click")
    elif key == pygame.K_4 and len(CROPS_KEYS) >= 4:
        selected_crop = CROPS_KEYS[3]
        selected_tool = 'Plant'
        play_sfx("click")
    elif key == pygame.K_5 and len(CROPS_KEYS) >= 5:
        selected_crop = CROPS_KEYS[4]
        selected_tool = 'Plant'
        play_sfx("click")
    elif key == pygame.K_p:
        selected_tool = 'Plant'
        play_sfx("click")
    elif key == pygame.K_w:
        selected_tool = 'Water'
        play_sfx("click")
    elif key == pygame.K_s:
        save_game()
    elif key == pygame.K_m:
        sfx_enabled = not sfx_enabled
        if sfx_enabled:
            play_sfx("click")
        add_floating_text("SFX ON" if sfx_enabled else "SFX OFF", 820, 38, (255, 235, 120), 55)

def handle_playing_click(mouse_x, mouse_y):
    global selected_ach_category, selected_tool, selected_crop, player_gold, sfx_enabled
    global has_big_water_can, has_fertilizer, has_worker, worker_timer, bob_action_cooldown
    global hide_kitchen_panel, hide_right_panel

    if selected_ach_category is not None:
        modal_rect = pygame.Rect(310, 125, 660, 560)
        close_btn = pygame.Rect(modal_rect.right - 115, modal_rect.y + 16, 95, 34)
        if selected_ach_category == "ComingSoon":
            cont_btn = pygame.Rect(modal_rect.centerx - 120, modal_rect.bottom - 56, 240, 38)
            if cont_btn.collidepoint(mouse_x, mouse_y):
                selected_ach_category = None
                play_sfx("click")
                return
        if selected_ach_category == "BobUpgrade":
            row_y = modal_rect.y + 74
            for spec in BOB_UPGRADE_SPECS:
                key = spec["key"]
                cur_lv = bob_upgrades.get(key, 0)
                up_btn = pygame.Rect(modal_rect.right - 168, row_y + 16, 128, 36)
                if up_btn.collidepoint(mouse_x, mouse_y):
                    if cur_lv < MAX_BOB_LEVEL:
                        cost = get_bob_upgrade_cost(key, cur_lv)
                        if player_gold >= cost:
                            player_gold -= cost
                            bob_upgrades[key] = cur_lv + 1
                            if key == "shift" and has_worker:
                                worker_timer += 15 * 60
                            play_sfx("coin")
                            add_floating_text(f"Bob {spec['title']} Lv.{cur_lv+1}!", up_btn.centerx, up_btn.y - 8, (255, 230, 80), 70)
                    return
                row_y += 90
        if close_btn.collidepoint(mouse_x, mouse_y) or not modal_rect.collidepoint(mouse_x, mouse_y):
            selected_ach_category = None
            play_sfx("click")
        return

    sfx_btn = pygame.Rect(865, 18, 86, 36)
    if sfx_btn.collidepoint(mouse_x, mouse_y):
        sfx_enabled = not sfx_enabled
        if sfx_enabled:
            play_sfx("click")
        return

    tog_kitchen_btn = pygame.Rect(958, 18, 138, 36)
    if tog_kitchen_btn.collidepoint(mouse_x, mouse_y):
        hide_kitchen_panel = not hide_kitchen_panel
        play_sfx("click")
        return

    tog_right_btn = pygame.Rect(1102, 18, 148, 36)
    if tog_right_btn.collidepoint(mouse_x, mouse_y):
        hide_right_panel = not hide_right_panel
        play_sfx("click")
        return

    if not hide_right_panel:
        right_x = 970
        cat_y = 205
        for cat_name in ACHIEVEMENT_CATEGORIES:
            cat_btn = pygame.Rect(right_x + 15, cat_y, 250, 30)
            if cat_btn.collidepoint(mouse_x, mouse_y):
                selected_ach_category = cat_name
                play_sfx("click")
                return
            cat_y += 35

        stats_btn = pygame.Rect(right_x + 15, 650, 250, 26)
        if stats_btn.collidepoint(mouse_x, mouse_y):
            selected_ach_category = "Stats"
            play_sfx("click")
            return

        guide_btn = pygame.Rect(right_x + 15, 680, 250, 26)
        if guide_btn.collidepoint(mouse_x, mouse_y):
            selected_ach_category = "Guide"
            play_sfx("click")
            return

        soon_btn = pygame.Rect(right_x + 15, 710, 250, 26)
        if soon_btn.collidepoint(mouse_x, mouse_y):
            selected_ach_category = "ComingSoon"
            play_sfx("click")
            return

    if 30 <= mouse_x <= 320:
        if 78 <= mouse_y <= 104:
            selected_tool = 'Plant' if mouse_x < 172 else 'Water'
            play_sfx("click")
            return

        crop_y = 112
        for c_name in CROPS_KEYS:
            if crop_y <= mouse_y <= crop_y + 24:
                selected_crop = c_name
                selected_tool = 'Plant'
                play_sfx("click")
                return
            crop_y += 26

        market_y = 267
        visible_market = get_visible_market_items()
        row_step = 22 if len(visible_market) <= 9 else max(15, int(205 // len(visible_market)))
        row_h = max(14, row_step - 1)
        for item_name in visible_market:
            if market_y <= mouse_y <= market_y + row_h:
                is_sell_all = (mouse_x >= 276)
                sell_item(item_name, (mouse_x, mouse_y), sell_all=is_sell_all)
                return
            market_y += row_step

        if 488 <= mouse_y <= 510 and not has_big_water_can:
            cost = 500 if game_mode == "NORMAL" else 1200
            if player_gold >= cost:
                player_gold -= cost
                has_big_water_can = True
                play_sfx("coin")
                add_floating_text("Big Can!", 175, 490, (120, 220, 255), 70)
            return

        if 512 <= mouse_y <= 534 and not has_fertilizer:
            cost = 300 if game_mode == "NORMAL" else 800
            if player_gold >= cost:
                player_gold -= cost
                has_fertilizer = True
                play_sfx("coin")
                add_floating_text("Fertilizer!", 175, 514, (130, 245, 150), 70)
            return

        if 536 <= mouse_y <= 558:
            if mouse_x < 224:
                cost = get_worker_hire_cost()
                if player_gold >= cost:
                    player_gold -= cost
                    has_worker = True
                    worker_timer = get_worker_shift_duration()
                    bob_action_cooldown = 0
                    play_sfx("coin")
                    add_floating_text("Bob Hired!", 125, 538, (255, 220, 120), 70)
            else:
                selected_ach_category = "BobUpgrade"
                play_sfx("click")
            return

        if 760 <= mouse_y <= 788:
            if mouse_x < 126:
                save_game()
            elif mouse_x < 222:
                load_game()
            else:
                reset_current_run(keep_mode=True)
            return

    if not hide_kitchen_panel and 350 <= mouse_x <= 940 and 560 <= mouse_y <= 795:
        dish_y = 595
        for dish_name in RECIPE_KEYS:
            cook_btn = pygame.Rect(730, dish_y + 2, 195, 34)
            if cook_btn.collidepoint(mouse_x, mouse_y):
                cook_dish(dish_name, cook_btn.center)
                return
            dish_y += 46

    for plot in plots:
        if plot['rect'].collidepoint(mouse_x, mouse_y):
            cx, cy = plot['rect'].centerx, plot['rect'].centery
            if not plot['unlocked']:
                if player_gold >= plot['unlock_cost']:
                    player_gold -= plot['unlock_cost']
                    plot['unlocked'] = True
                    play_sfx("coin")
                    add_floating_text("Unlocked!", cx, cy, (255, 230, 80), 65)
            elif selected_tool == 'Water':
                plot['watered'] = True
                stats['water_count'] += 1
                play_sfx("water")
                add_floating_text("Watered", cx, cy - 12, (130, 215, 255), 45)
                if has_big_water_can:
                    r, c = plot['row'], plot['col']
                    for p in plots:
                        if p['unlocked'] and abs(p['row'] - r) <= 1 and abs(p['col'] - c) <= 1:
                            p['watered'] = True
                            stats['water_count'] += 1
            elif selected_tool == 'Plant':
                if plot['state'] == 0:
                    seed_price = CROPS[selected_crop]['cost']
                    if player_gold >= seed_price:
                        play_sfx("plant")
                        plant_base_crop_on_plot(plot, selected_crop, seed_price, "-")
                elif plot['state'] == 2:
                    collect_harvest(plot, "+1")
            return

def draw_menu():
    screen.fill((30, 90, 60))
    title_surf = font_title.render("Just a normal farm game", True, YELLOW)
    screen.blit(title_surf, (SCREEN_WIDTH // 2 - title_surf.get_width() // 2, 180))

    btn_w, btn_h = 300, 60
    btn_x = SCREEN_WIDTH // 2 - btn_w // 2
    for label, by, col in [
        ("New Game", 320, (120, 220, 120)),
        ("Continue", 400, (240, 180, 120)),
        ("Exit Game", 480, (240, 100, 100))
    ]:
        rect = pygame.Rect(btn_x, by, btn_w, btn_h)
        pygame.draw.rect(screen, col, rect, border_radius=10)
        pygame.draw.rect(screen, BLACK, rect, 3, border_radius=10)
        lbl = font_title.render(label, True, BLACK)
        screen.blit(lbl, (rect.centerx - lbl.get_width() // 2, rect.centery - lbl.get_height() // 2))

def draw_mode_select():
    screen.fill((25, 70, 50))
    title_surf = font_title.render("SELECT DIFFICULTY MODE", True, YELLOW)
    screen.blit(title_surf, (SCREEN_WIDTH // 2 - title_surf.get_width() // 2, 60))

    norm_box = pygame.Rect(265, 140, 300, 310)
    pygame.draw.rect(screen, (240, 250, 240), norm_box, border_radius=12)
    pygame.draw.rect(screen, (80, 150, 80), norm_box, 3, border_radius=12)
    screen.blit(font_bold.render("NORMAL MODE", True, (40, 120, 40)), (norm_box.x + 85, norm_box.y + 15))
    for idx, line in enumerate([
        "- Standard growth speed",
        "- Starting gold: 200 Gold",
        "- Standard seed & land costs",
        "- Relaxed & balanced gameplay",
        "- Kitchen & NPC quests active"
    ]):
        screen.blit(font.render(line, True, BLACK), (norm_box.x + 20, norm_box.y + 55 + idx * 28))

    hard_box = pygame.Rect(715, 140, 300, 310)
    pygame.draw.rect(screen, (255, 235, 235), hard_box, border_radius=12)
    pygame.draw.rect(screen, (200, 70, 70), hard_box, 3, border_radius=12)
    screen.blit(font_bold.render("HARDCORE MODE", True, (180, 40, 40)), (hard_box.x + 75, hard_box.y + 15))
    for idx, line in enumerate([
        "- Crops take 4X longer to grow",
        "- Low starting gold: 80 Gold",
        "- Land costs 3X more expensive",
        "- Expensive seeds & tough economy",
        "- Extreme challenge for pros"
    ]):
        screen.blit(font.render(line, True, BLACK), (hard_box.x + 20, hard_box.y + 55 + idx * 28))

    normal_btn = pygame.Rect(265, 480, 300, 70)
    hardcore_btn = pygame.Rect(715, 480, 300, 70)
    back_btn = pygame.Rect(490, 640, 300, 60)

    pygame.draw.rect(screen, (100, 220, 100), normal_btn, border_radius=10)
    pygame.draw.rect(screen, BLACK, normal_btn, 3, border_radius=10)
    nt = font_btn.render("PLAY NORMAL", True, BLACK)
    screen.blit(nt, (normal_btn.centerx - nt.get_width() // 2, normal_btn.centery - nt.get_height() // 2))

    pygame.draw.rect(screen, (220, 80, 80), hardcore_btn, border_radius=10)
    pygame.draw.rect(screen, BLACK, hardcore_btn, 3, border_radius=10)
    ht = font_btn.render("PLAY HARDCORE", True, WHITE)
    screen.blit(ht, (hardcore_btn.centerx - ht.get_width() // 2, hardcore_btn.centery - ht.get_height() // 2))

    pygame.draw.rect(screen, (200, 200, 200), back_btn, border_radius=10)
    pygame.draw.rect(screen, BLACK, back_btn, 2, border_radius=10)
    bt = font_bold.render("Back to Menu", True, BLACK)
    screen.blit(bt, (back_btn.centerx - bt.get_width() // 2, back_btn.centery - bt.get_height() // 2))

def draw_top_bar(current_season):
    pygame.draw.rect(screen, DARK_GREEN, (20, 15, 835, 45), border_radius=12)
    pygame.draw.rect(screen, (50, 120, 70), (20, 15, 835, 45), 2, border_radius=12)
    time_str = "Night" if is_night else "Day"
    season_left_s = max(0, int((SEASON_DURATION - season_timer) // 60))
    weather_left_s = max(0, int((WEATHER_DURATION - weather_timer) // 60))

    gold_text = font_bold.render(f"Gold: {player_gold}G | {time_str} | {current_season} ({season_left_s}s) [{game_mode}]", True, YELLOW)
    screen.blit(gold_text, (34, 27))

    weather_color = (135, 206, 250) if current_weather == "Rainy" else ((255, 225, 65) if current_weather == "Sunny" else (255, 145, 70))
    weather_text = font_bold.render(f"Weather: {current_weather} ({weather_left_s}s)", True, weather_color)
    screen.blit(weather_text, (625, 27))

    sfx_rect = pygame.Rect(865, 18, 86, 36)
    pygame.draw.rect(screen, (220, 245, 225) if sfx_enabled else (235, 215, 215), sfx_rect, border_radius=8)
    pygame.draw.rect(screen, BLACK, sfx_rect, 2, border_radius=8)
    sfx_lbl = font_bold.render("SFX: ON" if sfx_enabled else "SFX: OFF", True, BLACK)
    screen.blit(sfx_lbl, (sfx_rect.centerx - sfx_lbl.get_width() // 2, sfx_rect.centery - sfx_lbl.get_height() // 2))

    k_rect = pygame.Rect(958, 18, 138, 36)
    pygame.draw.rect(screen, (255, 236, 185) if not hide_kitchen_panel else (225, 225, 225), k_rect, border_radius=8)
    pygame.draw.rect(screen, BLACK, k_rect, 2, border_radius=8)
    k_lbl = font_bold.render("Hide Kitchen [K]" if not hide_kitchen_panel else "Show Kitchen [K]", True, BLACK)
    screen.blit(k_lbl, (k_rect.centerx - k_lbl.get_width() // 2, k_rect.centery - k_lbl.get_height() // 2))

    r_rect = pygame.Rect(1102, 18, 148, 36)
    pygame.draw.rect(screen, (220, 240, 255) if not hide_right_panel else (225, 225, 225), r_rect, border_radius=8)
    pygame.draw.rect(screen, BLACK, r_rect, 2, border_radius=8)
    r_lbl = font_bold.render("Hide Info [R]" if not hide_right_panel else "Show Info [R]", True, BLACK)
    screen.blit(r_lbl, (r_rect.centerx - r_lbl.get_width() // 2, r_rect.centery - r_lbl.get_height() // 2))

def draw_left_panel(current_season):
    pygame.draw.rect(screen, (252, 238, 205), (20, 68, 310, 735), border_radius=12)
    pygame.draw.rect(screen, (100, 55, 20), (20, 68, 310, 735), 3, border_radius=12)

    plant_btn = pygame.Rect(30, 78, 140, 26)
    water_btn = pygame.Rect(175, 78, 140, 26)
    pygame.draw.rect(screen, (180, 245, 180) if selected_tool == 'Plant' else (235, 225, 210), plant_btn, border_radius=6)
    pygame.draw.rect(screen, (80, 50, 20), plant_btn, 2, border_radius=6)
    pygame.draw.rect(screen, (160, 210, 245) if selected_tool == 'Water' else (235, 225, 210), water_btn, border_radius=6)
    pygame.draw.rect(screen, (80, 50, 20), water_btn, 2, border_radius=6)
    screen.blit(font_bold.render("Tool: Plant [P]", True, BLACK), (42, 82))
    screen.blit(font_bold.render("Tool: Water [W]", True, BLACK), (186, 82))

    y_offset = 112
    for idx, (crop_name, data) in enumerate(CROPS.items()):
        is_sel = (selected_crop == crop_name and selected_tool == 'Plant')
        btn_rect = pygame.Rect(30, y_offset, 285, 24)
        pygame.draw.rect(screen, (255, 255, 255) if is_sel else data['ui_color'], btn_rect, border_radius=5)
        pygame.draw.rect(screen, (255, 100, 0) if is_sel else (120, 80, 40), btn_rect, 2, border_radius=5)
        tag = " [BEST]" if data['preferred_season'] == current_season else ""
        screen.blit(font.render(f"[{idx+1}] {crop_name}{tag} (-{data['cost']}G) [{inventory[crop_name]}]", True, BLACK), (36, y_offset + 3))
        y_offset += 26

    merchant_on = (current_event == "Traveling Merchant")
    market_title = "Market (Merchant x2 SALE!):" if merchant_on else "Market (Click=1, All=Sell All):"
    screen.blit(font_bold.render(market_title, True, (200, 50, 50) if merchant_on else (100, 50, 10)), (35, 246))

    visible_market = get_visible_market_items()
    row_step = 22 if len(visible_market) <= 9 else max(15, int(205 // len(visible_market)))
    row_h = max(14, row_step - 1)
    market_y = 267
    for item_name in visible_market:
        m_rect = pygame.Rect(30, market_y, 242, row_h)
        all_rect = pygame.Rect(276, market_y, 39, row_h)
        if item_name in MUTANT_INFO_BY_NAME:
            m_bg = (245, 225, 255)
        elif item_name.startswith("Giant "):
            m_bg = (255, 248, 200)
        elif merchant_on:
            m_bg = (255, 220, 220)
        elif item_name in RECIPES:
            m_bg = (255, 235, 215)
        else:
            m_bg = (255, 245, 220)
        pygame.draw.rect(screen, m_bg, m_rect, border_radius=4)
        pygame.draw.rect(screen, (200, 100, 50) if merchant_on else (150, 100, 50), m_rect, 1, border_radius=4)
        sell_val = get_dynamic_sell_price(item_name)
        trend = market_trends.get(item_name, "FLAT")
        trend_tag = "[^]" if trend == "UP" else ("[v]" if trend == "DOWN" else "[-]")
        trend_col = (20, 130, 45) if trend == "UP" else ((185, 35, 35) if trend == "DOWN" else (95, 85, 75))
        txt_y_off = 1 if row_h < 18 else 2
        screen.blit(font.render(f"{item_name}: {sell_val}G (x{inventory[item_name]})", True, BLACK), (36, market_y + txt_y_off))
        t_surf = font.render(trend_tag, True, trend_col)
        screen.blit(t_surf, (268 - t_surf.get_width(), market_y + txt_y_off))

        can_all = inventory[item_name] > 0
        pygame.draw.rect(screen, (255, 210, 130) if can_all else (225, 225, 225), all_rect, border_radius=4)
        pygame.draw.rect(screen, (140, 90, 30), all_rect, 1, border_radius=4)
        screen.blit(font.render("All", True, BLACK if can_all else (120, 120, 120)), (285, market_y + txt_y_off))
        market_y += row_step

    y_offset = 488
    wc_cost = 500 if game_mode == "NORMAL" else 1200
    up1_rect = pygame.Rect(30, y_offset, 285, 22)
    pygame.draw.rect(screen, (210, 210, 210) if has_big_water_can else (150, 225, 245), up1_rect, border_radius=5)
    pygame.draw.rect(screen, (80, 50, 20), up1_rect, 2, border_radius=5)
    screen.blit(font.render("Big Water Can (OWNED)" if has_big_water_can else f"Buy Big Water Can (-{wc_cost}G)", True, BLACK), (38, y_offset + 2))

    y_offset += 24
    fert_cost = 300 if game_mode == "NORMAL" else 800
    up2_rect = pygame.Rect(30, y_offset, 285, 22)
    pygame.draw.rect(screen, (210, 210, 210) if has_fertilizer else (150, 245, 160), up2_rect, border_radius=5)
    pygame.draw.rect(screen, (80, 50, 20), up2_rect, 2, border_radius=5)
    screen.blit(font.render("Fertilizer Boost (OWNED)" if has_fertilizer else f"Buy Fertilizer Speed (-{fert_cost}G)", True, BLACK), (38, y_offset + 2))

    y_offset += 24
    worker_cost = get_worker_hire_cost()
    shift_secs = get_worker_shift_duration() // 60
    up3_rect = pygame.Rect(30, y_offset, 192, 22)
    bob_up_btn = pygame.Rect(226, y_offset, 89, 22)
    if has_worker:
        w_txt = f"Bob ({int(worker_timer // 60)}s)"
        w_col = (220, 240, 220)
    else:
        w_txt = f"Hire Bob {shift_secs}s (-{worker_cost}G)"
        w_col = (255, 220, 150)
    pygame.draw.rect(screen, w_col, up3_rect, border_radius=5)
    pygame.draw.rect(screen, (80, 50, 20), up3_rect, 2, border_radius=5)
    screen.blit(font.render(w_txt, True, BLACK), (36, y_offset + 2))

    is_bob_modal = (selected_ach_category == "BobUpgrade")
    pygame.draw.rect(screen, (255, 215, 115) if is_bob_modal else (255, 238, 175), bob_up_btn, border_radius=5)
    pygame.draw.rect(screen, (130, 75, 15), bob_up_btn, 2, border_radius=5)
    screen.blit(font.render("Upgrade Bob", True, BLACK), (233, y_offset + 2))

    pygame.draw.rect(screen, (255, 240, 220), pygame.Rect(30, 608, 285, 48), border_radius=5)
    pygame.draw.rect(screen, (180, 100, 40), pygame.Rect(30, 608, 285, 48), 2, border_radius=5)
    kind_tag = "[Dish] " if active_npc_quest.get('is_dish') else ""
    screen.blit(font.render(f"NPC: {active_npc_quest['npc_name']} {kind_tag}", True, (140, 60, 0)), (38, 611))
    npc_prog_txt = f"Need: {active_npc_quest['current_count']}/{active_npc_quest['target_count']} {active_npc_quest['target_type']} (+{active_npc_quest['reward']}G)"
    screen.blit(font.render(npc_prog_txt, True, (0, 100, 0) if active_npc_quest['completed'] else BLACK), (38, 631))

    pygame.draw.rect(screen, (240, 230, 255), pygame.Rect(30, 658, 285, 42), border_radius=5)
    pygame.draw.rect(screen, (120, 80, 160), pygame.Rect(30, 658, 285, 42), 2, border_radius=5)
    prog_pct = 1.0 if quest_progress['completed'] else min(1.0, quest_progress['current_count'] / quest_progress['target_count'])
    screen.blit(font.render(quest_progress['description'], True, BLACK), (38, 661))
    pygame.draw.rect(screen, (210, 200, 230), pygame.Rect(38, 684, 269, 6), border_radius=3)
    if prog_pct > 0:
        pygame.draw.rect(screen, (100, 180, 100) if quest_progress['completed'] else (80, 120, 220), pygame.Rect(38, 684, int(269 * prog_pct), 6), border_radius=3)

    save_btn = pygame.Rect(30, 760, 92, 28)
    load_btn = pygame.Rect(128, 760, 92, 28)
    reset_btn = pygame.Rect(226, 760, 89, 28)
    pygame.draw.rect(screen, (120, 220, 120), save_btn, border_radius=6)
    pygame.draw.rect(screen, (50, 100, 50), save_btn, 2, border_radius=6)
    pygame.draw.rect(screen, (240, 180, 120), load_btn, border_radius=6)
    pygame.draw.rect(screen, (150, 90, 40), load_btn, 2, border_radius=6)
    pygame.draw.rect(screen, (245, 130, 130), reset_btn, border_radius=6)
    pygame.draw.rect(screen, (140, 40, 40), reset_btn, 2, border_radius=6)
    screen.blit(font.render("Save [S]", True, BLACK), (48, 766))
    screen.blit(font.render("Load", True, BLACK), (158, 766))
    screen.blit(font.render("Reset", True, BLACK), (252, 766))

def draw_kitchen_panel(current_season):
    if hide_kitchen_panel:
        mini_box = pygame.Rect(350, 560, 590, 34)
        pygame.draw.rect(screen, (255, 246, 228), mini_box, border_radius=10)
        pygame.draw.rect(screen, (140, 75, 25), mini_box, 2, border_radius=10)
        screen.blit(font_bold.render("KITCHEN COLLAPSED — Press [K] or 'Show Kitchen [K]' to expand", True, (130, 55, 10)), (365, 568))
        return

    kitchen_box = pygame.Rect(350, 560, 590, 243)
    pygame.draw.rect(screen, (255, 246, 228), kitchen_box, border_radius=12)
    pygame.draw.rect(screen, (140, 75, 25), kitchen_box, 3, border_radius=12)
    screen.blit(font_bold.render("KITCHEN / CRAFTING (Turn Crops into High-Value Dishes):", True, (130, 55, 10)), (365, 568))

    dish_y = 595
    for dish_name in RECIPE_KEYS:
        r_info = RECIPES[dish_name]
        cookable = can_cook(dish_name)
        fav_tag = " [SEASON+]" if r_info.get('fav_season') == current_season else ""
        row_rect = pygame.Rect(362, dish_y, 358, 38)
        pygame.draw.rect(screen, (255, 252, 245), row_rect, border_radius=6)
        pygame.draw.rect(screen, (190, 140, 90), row_rect, 1, border_radius=6)
        screen.blit(font_bold.render(f"{dish_name}{fav_tag} [x{inventory[dish_name]}] - Base {r_info['base_price']}G", True, BLACK), (370, dish_y + 3))
        screen.blit(font.render(f"Needs: {r_info['recipe_short']}", True, (90, 60, 30)), (370, dish_y + 20))

        cook_btn = pygame.Rect(730, dish_y + 2, 195, 34)
        pygame.draw.rect(screen, (130, 225, 140) if cookable else (215, 215, 215), cook_btn, border_radius=6)
        pygame.draw.rect(screen, BLACK, cook_btn, 2, border_radius=6)
        cook_txt = font_bold.render("Cook Dish" if cookable else "Missing Crops", True, BLACK if cookable else (110, 110, 110))
        screen.blit(cook_txt, (cook_btn.centerx - cook_txt.get_width() // 2, cook_btn.centery - cook_txt.get_height() // 2))
        dish_y += 46

def draw_right_panel():
    if hide_right_panel:
        mini_r = pygame.Rect(970, 70, 280, 34)
        pygame.draw.rect(screen, (245, 235, 210), mini_r, border_radius=10)
        pygame.draw.rect(screen, (100, 55, 20), mini_r, 2, border_radius=10)
        screen.blit(font_bold.render("INFO PANEL HIDDEN [R]", True, (100, 50, 10)), (986, 78))
        return

    right_x = 970
    pygame.draw.rect(screen, (245, 235, 210), (right_x, 70, 280, 735), border_radius=12)
    pygame.draw.rect(screen, (100, 55, 20), (right_x, 70, 280, 735), 3, border_radius=12)

    pygame.draw.rect(screen, (255, 250, 230), pygame.Rect(right_x + 10, 80, 260, 75), border_radius=8)
    pygame.draw.rect(screen, (180, 130, 70), pygame.Rect(right_x + 10, 80, 260, 75), 2, border_radius=8)

    screen.blit(font_bold.render("Active Event:", True, (120, 60, 0)), (right_x + 20, 88))
    screen.blit(font.render(current_event if current_event != "None" else "Peaceful (None)", True, BLACK), (right_x + 20, 110))

    secs_left = max(0, int((EVENT_DURATION - event_timer) // 60))
    bar_width = int(240 * (max(0, EVENT_DURATION - event_timer) / EVENT_DURATION))
    pygame.draw.rect(screen, (220, 220, 220), pygame.Rect(right_x + 20, 133, 240, 12), border_radius=6)
    if bar_width > 0:
        pygame.draw.rect(screen, (255, 140, 0), pygame.Rect(right_x + 20, 133, bar_width, 12), border_radius=6)
    cd_surf = pygame.font.SysFont("Arial", 13).render(f"Ends in: {secs_left}s", True, BLACK)
    screen.blit(cd_surf, (right_x + 100, 132))

    completed_cnt = get_completed_achievements_count()
    screen.blit(font_bold.render(f"Achievements: {completed_cnt} / {len(ACHIEVEMENTS)}", True, (100, 50, 10)), (right_x + 15, 168))
    screen.blit(font.render("Click a topic to view achievements:", True, (90, 70, 50)), (right_x + 15, 188))

    cat_y = 205
    for cat_name in ACHIEVEMENT_CATEGORIES:
        cat_items = [a for a in ACHIEVEMENTS.values() if a['category'] == cat_name]
        cat_done = sum(1 for a in cat_items if a['unlocked'])
        cat_btn = pygame.Rect(right_x + 15, cat_y, 250, 30)
        is_open = (selected_ach_category == cat_name)
        pygame.draw.rect(screen, (255, 225, 140) if is_open else (255, 250, 235), cat_btn, border_radius=6)
        pygame.draw.rect(screen, (140, 85, 30), cat_btn, 2, border_radius=6)
        screen.blit(font_bold.render(f"{cat_name} ({cat_done}/{len(cat_items)})", True, BLACK), (cat_btn.x + 12, cat_btn.y + 6))
        cat_y += 35

    stats_btn = pygame.Rect(right_x + 15, 650, 250, 26)
    is_stats_open = (selected_ach_category == "Stats")
    pygame.draw.rect(screen, (205, 235, 255) if is_stats_open else (235, 245, 255), stats_btn, border_radius=6)
    pygame.draw.rect(screen, (40, 95, 145), stats_btn, 2, border_radius=6)
    screen.blit(font_bold.render("Farm Stats Overview", True, BLACK), (stats_btn.x + 12, stats_btn.y + 4))

    guide_btn = pygame.Rect(right_x + 15, 680, 250, 26)
    is_guide_open = (selected_ach_category == "Guide")
    pygame.draw.rect(screen, (255, 235, 175) if is_guide_open else (255, 248, 220), guide_btn, border_radius=6)
    pygame.draw.rect(screen, (135, 85, 20), guide_btn, 2, border_radius=6)
    screen.blit(font_bold.render("Handbook / Guide [H]", True, BLACK), (guide_btn.x + 12, guide_btn.y + 4))

    soon_btn = pygame.Rect(right_x + 15, 710, 250, 26)
    is_soon_open = (selected_ach_category == "ComingSoon")
    ready_now = is_game_complete_ready()
    pygame.draw.rect(screen, (255, 215, 115) if (is_soon_open or ready_now) else (255, 242, 200), soon_btn, border_radius=6)
    pygame.draw.rect(screen, (165, 95, 15), soon_btn, 2, border_radius=6)
    screen.blit(font_bold.render("Complete / Coming Soon", True, BLACK), (soon_btn.x + 12, soon_btn.y + 4))

    prev_y = 742
    screen.blit(font.render(f"Planted: {stats['total_planted']} | Harvested: {stats['total_harvested']}", True, (55, 45, 35)), (right_x + 18, prev_y))
    screen.blit(font.render(f"Cooked: {stats['total_cooked']} | Mutants: {len(discovered_mutations)}/10", True, (55, 45, 35)), (right_x + 18, prev_y + 19))
    screen.blit(font.render(f"Total Gold Earned: {stats['total_gold_earned']}G", True, (120, 75, 0)), (right_x + 18, prev_y + 38))

def draw_farm_grid():
    for plot in plots:
        r = plot['rect']
        if not plot['unlocked']:
            pygame.draw.rect(screen, GRAY, r, border_radius=10)
            pygame.draw.rect(screen, BLACK, r, 2, border_radius=10)
            screen.blit(font.render("LOCKED", True, BLACK), (r.x + 10, r.y + 18))
            screen.blit(font.render(f"{plot['unlock_cost']}G", True, BLACK), (r.x + 12, r.y + 40))
            continue

        if plot['state'] == 0:
            current_color = WET_BROWN if plot['watered'] else BROWN
        else:
            _, grow_col, ready_col, _ = get_crop_visual_and_time(plot['crop_type'])
            current_color = grow_col if plot['state'] == 1 else ready_col

        pygame.draw.rect(screen, current_color, r, border_radius=10)
        if plot.get('is_mutant'):
            border_col = (235, 120, 255)
            border_th = 4
        elif plot.get('is_giant'):
            border_col = (255, 225, 45)
            border_th = 4
        else:
            border_col = (100, 200, 255) if plot['watered'] else BLACK
            border_th = 4 if plot['watered'] else 2
        pygame.draw.rect(screen, border_col, r, border_th, border_radius=10)

        if plot['watered']:
            pygame.draw.circle(screen, (90, 195, 255), (r.right - 10, r.y + 10), 4)

        if plot['state'] == 0:
            soil_lbl = "Wet" if plot['watered'] else "Dry"
            screen.blit(font.render(soil_lbl, True, WHITE), (r.x + 22, r.y + 27))
        elif plot['state'] == 1:
            c_time, _, _, _ = get_crop_visual_and_time(plot['crop_type'])
            pct = min(1.0, plot['timer'] / c_time)
            pygame.draw.rect(screen, (40, 40, 40), (r.x + 8, r.bottom - 12, r.width - 16, 5), border_radius=2)
            pygame.draw.rect(screen, (140, 240, 110), (r.x + 8, r.bottom - 12, int((r.width - 16) * pct), 5), border_radius=2)

            if plot.get('is_giant'):
                screen.blit(font.render("GIANT", True, YELLOW), (r.x + 15, r.y + 8))
            elif plot.get('is_mutant'):
                screen.blit(font.render("MUTANT", True, (255, 210, 255)), (r.x + 10, r.y + 8))

            if not plot['watered']:
                screen.blit(font.render("Need H2O", True, WHITE), (r.x + 5, r.y + 27))
            else:
                secs_left_crop = str(max(0, int((c_time - plot['timer']) // 60 + 1)))
                screen.blit(font.render(secs_left_crop + "s", True, WHITE), (r.x + 25, r.y + 27))
        elif plot['state'] == 2:
            if plot.get('is_giant'):
                screen.blit(font.render("GIANT!", True, YELLOW), (r.x + 14, r.y + 10))
            elif plot.get('is_mutant'):
                screen.blit(font.render("MUTANT!", True, (255, 210, 255)), (r.x + 9, r.y + 10))
            screen.blit(font_bold.render("Harvest", True, WHITE), (r.x + 9, r.y + 29))

def draw_season_and_weather_effects(current_season):
    wx_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)

    if current_season == "Spring":
        for sx, sy, _, _ in season_particles:
            pygame.draw.circle(wx_surf, (255, 195, 220, 145), (int(sx), int(sy)), 4)
    elif current_season == "Summer":
        wx_surf.fill((255, 225, 110, 16))
        for sx, sy, _, _ in season_particles[:16]:
            pygame.draw.circle(wx_surf, (255, 245, 150, 95), (int(sx), int(sy)), 3)
    elif current_season == "Autumn":
        wx_surf.fill((215, 130, 55, 18))
        for sx, sy, _, _ in season_particles:
            pygame.draw.ellipse(wx_surf, (225, 115, 35, 160), (int(sx), int(sy), 8, 5))
    elif current_season == "Winter":
        wx_surf.fill((210, 235, 255, 24))
        for sx, sy, _, _ in season_particles:
            pygame.draw.circle(wx_surf, (255, 255, 255, 195), (int(sx), int(sy)), 4)

    if current_weather == "Rainy":
        wx_surf.fill((35, 65, 115, 42))
        for rx, ry, _ in rain_drops:
            pygame.draw.line(wx_surf, (165, 225, 255, 175), (int(rx), int(ry)), (int(rx - 5), int(ry + 14)), 2)
    elif current_weather == "Sunny":
        pygame.draw.circle(wx_surf, (255, 235, 110, 48), (920, 95), 72)
        pygame.draw.circle(wx_surf, (255, 245, 165, 85), (920, 95), 36)
        for ray_idx in range(8):
            ang = ray_idx * (math.pi / 4.0)
            x2 = 920 + int(math.cos(ang) * 95)
            y2 = 95 + int(math.sin(ang) * 95)
            pygame.draw.line(wx_surf, (255, 240, 145, 75), (920, 95), (x2, y2), 3)
    elif current_weather == "Drought":
        wx_surf.fill((235, 125, 40, 44))

    screen.blit(wx_surf, (0, 0))

def draw_floating_texts():
    for ft in floating_texts:
        surf = font_bold.render(ft['text'], True, ft['color'])
        shadow = font_bold.render(ft['text'], True, BLACK)
        x_pos = int(ft['x'] - surf.get_width() // 2)
        y_pos = int(ft['y'])
        screen.blit(shadow, (x_pos + 1, y_pos + 1))
        screen.blit(surf, (x_pos, y_pos))

def draw_achievements_modal():
    if selected_ach_category is None:
        return
    dim_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    dim_surf.fill((0, 0, 0, 130))
    screen.blit(dim_surf, (0, 0))

    modal_rect = pygame.Rect(310, 125, 660, 560)
    pygame.draw.rect(screen, (255, 249, 232), modal_rect, border_radius=14)
    pygame.draw.rect(screen, (110, 60, 20), modal_rect, 4, border_radius=14)

    close_btn = pygame.Rect(modal_rect.right - 115, modal_rect.y + 16, 95, 34)
    pygame.draw.rect(screen, (235, 110, 110), close_btn, border_radius=8)
    pygame.draw.rect(screen, BLACK, close_btn, 2, border_radius=8)
    close_lbl = font_bold.render("Close [ESC]", True, WHITE)
    screen.blit(close_lbl, (close_btn.centerx - close_lbl.get_width() // 2, close_btn.centery - close_lbl.get_height() // 2))

    if selected_ach_category == "ComingSoon":
        screen.blit(font_btn.render("Farm Completion & Coming Soon", True, (110, 50, 10)), (modal_rect.x + 24, modal_rect.y + 18))

        ach_done = get_completed_achievements_count()
        plots_done = sum(1 for p in plots if p['unlocked'])
        bob_lv_sum = sum(bob_upgrades.get(s["key"], 0) for s in BOB_UPGRADE_SPECS)
        bob_lv_max = len(BOB_UPGRADE_SPECS) * MAX_BOB_LEVEL
        core_up_done = (1 if has_big_water_can else 0) + (1 if has_fertilizer else 0)
        up_all_ok = are_all_upgrades_bought()
        gold_50k_ok = (player_gold >= 50000 or stats['total_gold_earned'] >= 50000)

        checklist = [
            ("Done all achievements", f"{ach_done}/{len(ACHIEVEMENTS)}", ach_done == len(ACHIEVEMENTS)),
            (f"Buy all crop slots ({len(plots)} plots)", f"{plots_done}/{len(plots)}", plots_done == len(plots)),
            ("Buy all upgrades (Tools + Bob)", f"Tools {core_up_done}/2 | Bob {bob_lv_sum}/{bob_lv_max}", up_all_ok),
            ("Have 50k gold (Optional)", f"{player_gold}G (Earned {stats['total_gold_earned']}G)", gold_50k_ok)
        ]

        cy = modal_rect.y + 72
        for lbl, val_str, done_flag in checklist:
            row = pygame.Rect(modal_rect.x + 24, cy, modal_rect.width - 48, 54)
            pygame.draw.rect(screen, (232, 252, 235) if done_flag else (255, 252, 245), row, border_radius=8)
            pygame.draw.rect(screen, (45, 145, 70) if done_flag else (175, 135, 85), row, 2, border_radius=8)
            st_txt = "[DONE]" if done_flag else "[TODO]"
            st_col = (0, 130, 40) if done_flag else (150, 85, 20)
            screen.blit(font_bold.render(f"{st_txt} {lbl}", True, st_col if done_flag else BLACK), (row.x + 14, row.y + 10))
            screen.blit(font.render(val_str, True, (50, 45, 40)), (row.x + 14, row.y + 31))
            cy += 64

        soon_banner = pygame.Rect(modal_rect.x + 24, cy + 4, modal_rect.width - 48, 106)
        banner_bg = (255, 236, 155) if is_game_complete_ready() else (245, 240, 230)
        pygame.draw.rect(screen, banner_bg, soon_banner, border_radius=10)
        pygame.draw.rect(screen, (175, 105, 20), soon_banner, 3, border_radius=10)
        badge = "COMING SOON — CHAPTER COMPLETE!" if is_game_complete_ready() else "COMING SOON — IN PROGRESS"
        screen.blit(font_bold.render(badge, True, (130, 55, 5)), (soon_banner.x + 16, soon_banner.y + 12))
        screen.blit(font.render(f"Mode: {game_mode} | Mutants Discovered: {len(discovered_mutations)}/10 | Giants: {stats['giants_grown']}", True, BLACK), (soon_banner.x + 16, soon_banner.y + 42))
        screen.blit(font.render("More seasons, farm pets, and new quests are coming soon. Keep playing or reset anytime!", True, (65, 55, 45)), (soon_banner.x + 16, soon_banner.y + 68))

        cont_btn = pygame.Rect(modal_rect.centerx - 120, modal_rect.bottom - 56, 240, 38)
        pygame.draw.rect(screen, (130, 225, 140), cont_btn, border_radius=8)
        pygame.draw.rect(screen, BLACK, cont_btn, 2, border_radius=8)
        c_lbl = font_bold.render("Continue Playing", True, BLACK)
        screen.blit(c_lbl, (cont_btn.centerx - c_lbl.get_width() // 2, cont_btn.centery - c_lbl.get_height() // 2))
        return

    if selected_ach_category == "BobUpgrade":
        screen.blit(font_btn.render("Helper Bob Upgrades", True, (110, 50, 10)), (modal_rect.x + 24, modal_rect.y + 18))
        row_y = modal_rect.y + 74
        for spec in BOB_UPGRADE_SPECS:
            key = spec["key"]
            cur_lv = bob_upgrades.get(key, 0)
            card = pygame.Rect(modal_rect.x + 24, row_y, modal_rect.width - 48, 78)
            pygame.draw.rect(screen, (255, 253, 246), card, border_radius=8)
            pygame.draw.rect(screen, (165, 120, 65), card, 2, border_radius=8)

            screen.blit(font_bold.render(f"{spec['title']}  [Lv.{cur_lv}/{MAX_BOB_LEVEL}]", True, (115, 55, 12)), (card.x + 14, card.y + 10))
            cur_desc = describe_bob_level(key, cur_lv)
            if cur_lv < MAX_BOB_LEVEL:
                nxt_desc = describe_bob_level(key, cur_lv + 1)
                flow_txt = f"{cur_desc}  ->  {nxt_desc}"
            else:
                flow_txt = f"{cur_desc}  (MAX LEVEL)"
            screen.blit(font.render(flow_txt, True, (45, 40, 35)), (card.x + 14, card.y + 34))

            pip_x = card.x + 14
            for pip_i in range(MAX_BOB_LEVEL):
                pip_col = (245, 175, 45) if pip_i < cur_lv else (220, 215, 205)
                pygame.draw.rect(screen, pip_col, pygame.Rect(pip_x + pip_i * 34, card.y + 56, 28, 10), border_radius=3)

            up_btn = pygame.Rect(modal_rect.right - 168, row_y + 16, 128, 36)
            if cur_lv >= MAX_BOB_LEVEL:
                pygame.draw.rect(screen, (205, 225, 205), up_btn, border_radius=7)
                pygame.draw.rect(screen, (90, 120, 90), up_btn, 2, border_radius=7)
                b_lbl = font_bold.render("MAXED", True, (40, 90, 40))
            else:
                cost = get_bob_upgrade_cost(key, cur_lv)
                can_buy = player_gold >= cost
                pygame.draw.rect(screen, (130, 225, 140) if can_buy else (220, 220, 220), up_btn, border_radius=7)
                pygame.draw.rect(screen, BLACK, up_btn, 2, border_radius=7)
                b_lbl = font_bold.render(f"Upgrade -{cost}G", True, BLACK if can_buy else (110, 110, 110))
            screen.blit(b_lbl, (up_btn.centerx - b_lbl.get_width() // 2, up_btn.centery - b_lbl.get_height() // 2))
            row_y += 90
        return

    if selected_ach_category == "Guide":
        screen.blit(font_btn.render("Farmer Handbook / Quick Guide", True, (110, 50, 10)), (modal_rect.x + 24, modal_rect.y + 18))
        sections = [
            ("Crops & Seasons", [
                "Crops only grow when watered. Matching preferred_season gives 2x speed.",
                "Spring: Tomato, Carrot | Summer: Corn | Autumn: Potato, Pumpkin."
            ]),
            ("Kitchen & Market", [
                "Cook dishes in Kitchen for higher base prices; matching fav_season boosts value.",
                "Click a market row to sell 1, or click 'All' to sell the full stack."
            ]),
            ("Weather, Events & Bob", [
                "Rainy waters unlocked plots continuously & speeds growth; Merchant doubles sell prices.",
                "Bob waters, plants selected crop, and harvests (shorter shift in Hardcore)."
            ]),
            ("Hotkeys", [
                "1-5: Crop | P: Plant | W: Water | K: Toggle Kitchen | R: Toggle Info | S: Save | H: Guide"
            ])
        ]
        gy = modal_rect.y + 66
        for sec_title, sec_lines in sections:
            sec_h = 46 + len(sec_lines) * 20
            box = pygame.Rect(modal_rect.x + 24, gy, modal_rect.width - 48, sec_h)
            pygame.draw.rect(screen, (255, 253, 246), box, border_radius=8)
            pygame.draw.rect(screen, (175, 135, 85), box, 2, border_radius=8)
            screen.blit(font_bold.render(sec_title, True, (125, 60, 15)), (box.x + 14, box.y + 8))
            for idx, line in enumerate(sec_lines):
                screen.blit(font.render(f"- {line}", True, (45, 40, 35)), (box.x + 18, box.y + 28 + idx * 20))
            gy += sec_h + 10
        return

    if selected_ach_category == "Stats":
        screen.blit(font_btn.render("Farm Statistics Overview", True, (30, 75, 120)), (modal_rect.x + 24, modal_rect.y + 18))
        unlocked_plots = sum(1 for p in plots if p['unlocked'])
        stat_rows = [
            ("Total Gold Earned", f"{stats['total_gold_earned']}G"),
            ("Current Gold", f"{player_gold}G"),
            ("Crops Planted", str(stats['total_planted'])),
            ("Crops Harvested", str(stats['total_harvested'])),
            ("Dishes Cooked", str(stats['total_cooked'])),
            ("Quests Completed", str(stats['quests_completed'])),
            ("Mutants Discovered", f"{len(discovered_mutations)} / 10"),
            ("Giant Crops Grown", str(stats['giants_grown'])),
            ("Unlocked Plots", f"{unlocked_plots} / {len(plots)}"),
            ("Achievements Unlocked", f"{get_completed_achievements_count()} / {len(ACHIEVEMENTS)}")
        ]
        col_w = 292
        for idx, (k_lbl, v_lbl) in enumerate(stat_rows):
            col_i = idx % 2
            row_i = idx // 2
            card = pygame.Rect(modal_rect.x + 24 + col_i * (col_w + 20), modal_rect.y + 76 + row_i * 76, col_w, 62)
            pygame.draw.rect(screen, (245, 250, 255), card, border_radius=8)
            pygame.draw.rect(screen, (110, 155, 195), card, 2, border_radius=8)
            screen.blit(font.render(k_lbl, True, (70, 80, 90)), (card.x + 14, card.y + 10))
            screen.blit(font_bold.render(v_lbl, True, (20, 55, 95)), (card.x + 14, card.y + 32))
        return

    cat_ach_list = [a for a in ACHIEVEMENTS.values() if a['category'] == selected_ach_category]
    cat_done_cnt = sum(1 for a in cat_ach_list if a['unlocked'])
    screen.blit(font_btn.render(f"{selected_ach_category} Achievements ({cat_done_cnt}/{len(cat_ach_list)})", True, (110, 50, 10)), (modal_rect.x + 24, modal_rect.y + 18))

    row_y = modal_rect.y + 68
    card_h = 72 if len(cat_ach_list) > 4 else 86
    card_step = 78 if len(cat_ach_list) > 4 else 98
    for ach in cat_ach_list:
        card_rect = pygame.Rect(modal_rect.x + 24, row_y, modal_rect.width - 48, card_h)
        card_bg = (232, 252, 235) if ach['unlocked'] else (245, 240, 230)
        card_border = (40, 150, 70) if ach['unlocked'] else (170, 155, 135)
        pygame.draw.rect(screen, card_bg, card_rect, border_radius=10)
        pygame.draw.rect(screen, card_border, card_rect, 2, border_radius=10)

        status_tag = "[UNLOCKED]" if ach['unlocked'] else "[LOCKED]"
        status_col = (0, 130, 40) if ach['unlocked'] else (120, 120, 120)
        screen.blit(font_bold.render(f"{ach['name']}  {status_tag}", True, status_col if ach['unlocked'] else BLACK), (card_rect.x + 16, card_rect.y + 8))
        screen.blit(font.render(f"Goal: {ach['desc']}", True, (60, 50, 40)), (card_rect.x + 16, card_rect.y + 30))
        screen.blit(font_bold.render(f"Reward: +{ach['reward']}G", True, (160, 100, 0)), (card_rect.x + 16, card_rect.y + 50))
        row_y += card_step

def draw_playing_screen():
    current_season = SEASONS[current_season_idx]
    season_bg = {
        "Spring": (54, 150, 92),
        "Summer": (46, 139, 87),
        "Autumn": (118, 112, 54),
        "Winter": (195, 218, 236)
    }
    screen.fill(season_bg.get(current_season, GREEN))

    lighting_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    if 600 <= day_time_counter < 1200:
        lighting_surf.fill((255, 180, 80, 20))
    elif 1200 <= day_time_counter < 1800:
        lighting_surf.fill((255, 100, 40, 40))
    elif day_time_counter >= 1800 or day_time_counter < 300:
        lighting_surf.fill((10, 15, 60, 110))

    draw_top_bar(current_season)
    draw_left_panel(current_season)
    draw_kitchen_panel(current_season)
    draw_right_panel()
    draw_farm_grid()
    draw_season_and_weather_effects(current_season)

    if notification_timer > 0:
        notif_rect = pygame.Rect(346, 72, 606, 35)
        pygame.draw.rect(screen, (255, 240, 150), notif_rect, border_radius=8)
        pygame.draw.rect(screen, (200, 150, 50), notif_rect, 2, border_radius=8)
        notif_surf = font_bold.render(event_notification, True, (120, 60, 0))
        screen.blit(notif_surf, (notif_rect.x + 15, notif_rect.y + 8))

    if transition_banner_timer > 0:
        b_rect = pygame.Rect(370, 250, 540, 76)
        pygame.draw.rect(screen, transition_banner_color, b_rect, border_radius=12)
        pygame.draw.rect(screen, BLACK, b_rect, 3, border_radius=12)
        t_lbl = font_btn.render(transition_banner_text, True, BLACK)
        s_lbl = font_bold.render(transition_banner_sub, True, (40, 35, 30))
        screen.blit(t_lbl, (b_rect.centerx - t_lbl.get_width() // 2, b_rect.y + 10))
        screen.blit(s_lbl, (b_rect.centerx - s_lbl.get_width() // 2, b_rect.y + 46))

    screen.blit(lighting_surf, (0, 0))
    draw_floating_texts()
    draw_achievements_modal()

if __name__ == "__main__":
    clock = pygame.time.Clock()

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if game_state == "PLAYING":
                    save_game()
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                handle_keydown(event.key)

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_x, mouse_y = event.pos
                if game_state == "MENU":
                    if 490 <= mouse_x <= 790 and 320 <= mouse_y <= 380:
                        play_sfx("click")
                        game_state = "NEW_GAME_SELECT"
                    elif 490 <= mouse_x <= 790 and 400 <= mouse_y <= 460:
                        load_game()
                        game_state = "PLAYING"
                    elif 490 <= mouse_x <= 790 and 480 <= mouse_y <= 540:
                        pygame.quit()
                        sys.exit()
                elif game_state == "NEW_GAME_SELECT":
                    if 265 <= mouse_x <= 565 and 480 <= mouse_y <= 550:
                        start_new_game("NORMAL")
                    elif 715 <= mouse_x <= 1015 and 480 <= mouse_y <= 550:
                        start_new_game("HARDCORE")
                    elif 490 <= mouse_x <= 790 and 640 <= mouse_y <= 700:
                        play_sfx("click")
                        game_state = "MENU"
                elif game_state == "PLAYING":
                    handle_playing_click(mouse_x, mouse_y)

        if game_state == "PLAYING":
            update_world_and_crops()

        if game_state == "MENU":
            draw_menu()
        elif game_state == "NEW_GAME_SELECT":
            draw_mode_select()
        elif game_state == "PLAYING":
            draw_playing_screen()

        pygame.display.flip()
        clock.tick(60)