from flask import Flask, send_from_directory, request
from flask_socketio import SocketIO, join_room, emit
import random
import string
import os
import secrets

# =========================
# Flask / Socket.IO 설정
# =========================
app = Flask(__name__, static_folder="../web", static_url_path="")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="gevent")

# =========================
# 인메모리 상태
# =========================
rooms = {}        # code -> room dict
player_room = {}  # sid -> code

def gen_code(n=5):
    return "".join(random.choice(string.ascii_uppercase) for _ in range(n))

@app.route("/")
def index():
    return send_from_directory("../web", "index.html")

# =========================
# 카드/역할/유틸
# =========================
def build_deck_basic():
    """
    실제 카드 무늬/숫자를 포함한 기본 덱
    suit: heart / diamond / club / spade
    rank: A, 2~10, J, Q, K
    """
    deck = []

    def add_card(name, ctype, color, suit, rank, meta=None):
        card = {
            "id": f"{ctype}-{suit}-{rank}-{random.randint(1000,9999)}",
            "name": name,
            "type": ctype,
            "color": color,
            "suit": suit,
            "rank": str(rank)
        }
        if meta:
            card.update(meta)
        deck.append(card)

    # 갈색 카드
    add_card("뱅!", "BANG", "brown", "heart", "Q")
    add_card("뱅!", "BANG", "brown", "heart", "K")
    add_card("뱅!", "BANG", "brown", "heart", "A")

    for rank in ["2","3","4","5","6","7","8","9","10","J","Q","K","A"]:
        add_card("뱅!", "BANG", "brown", "diamond", rank)

    for rank in ["2","3","4","5","6","7","8","9"]:
        add_card("뱅!", "BANG", "brown", "club", rank)

    add_card("뱅!", "BANG", "brown", "spade", "A")

    for rank in ["2","3","4","5","6","7","8"]:
        add_card("빗나감!", "MISSED", "brown", "spade", rank)

    for rank in ["10","J","Q","K","A"]:
        add_card("빗나감!", "MISSED", "brown", "club", rank)

    for rank in ["6","7","8","9","10","J"]:
        add_card("맥주", "BEER", "brown", "heart", rank)

    add_card("캣 벌로우", "CATBALOU", "brown", "diamond", "9")
    add_card("캣 벌로우", "CATBALOU", "brown", "diamond", "10")
    add_card("캣 벌로우", "CATBALOU", "brown", "diamond", "J")
    add_card("캣 벌로우", "CATBALOU", "brown", "heart", "K")

    add_card("결투", "DUEL", "brown", "diamond", "Q")
    add_card("결투", "DUEL", "brown", "club", "8")
    add_card("결투", "DUEL", "brown", "spade", "J")

    add_card("기관총", "GATLING", "brown", "heart", "10")

    add_card("인디언!", "INDIANS", "brown", "diamond", "K")
    add_card("인디언!", "INDIANS", "brown", "diamond", "A")

    add_card("강탈!", "PANIC", "brown", "diamond", "8")
    add_card("강탈!", "PANIC", "brown", "heart", "J")
    add_card("강탈!", "PANIC", "brown", "heart", "Q")
    add_card("강탈!", "PANIC", "brown", "heart", "A")

    add_card("주점", "SALOON", "brown", "heart", "5")
    add_card("역마차", "STAGECOACH", "brown", "spade", "9")
    add_card("역마차", "STAGECOACH", "brown", "spade", "9")
    add_card("웰스 파고 은행", "WELLS_FARGO", "brown", "heart", "3")

    add_card("잡화점", "GENERAL_STORE", "brown", "club", "9")
    add_card("잡화점", "GENERAL_STORE", "brown", "spade", "Q")

    # 파란색 카드
    add_card("술통", "BARREL", "blue", "spade", "Q")
    add_card("술통", "BARREL", "blue", "spade", "K")

    add_card("다이너마이트", "DYNAMITE", "blue", "heart", "2")

    add_card("감옥", "JAIL", "blue", "heart", "4")
    add_card("감옥", "JAIL", "blue", "spade", "10")
    add_card("감옥", "JAIL", "blue", "spade", "J")

    add_card("야생마", "MUSTANG", "blue", "heart", "8")
    add_card("야생마", "MUSTANG", "blue", "heart", "9")

    add_card("조준경", "SCOPE", "blue", "spade", "A")

    add_card("레밍턴", "WEAPON", "blue", "club", "K", {"weapon": "REMINGTON"})
    add_card("카빈", "WEAPON", "blue", "club", "A", {"weapon": "CARBINE"})

    add_card("스코필드", "WEAPON", "blue", "club", "J", {"weapon": "SCHOFIELD"})
    add_card("스코필드", "WEAPON", "blue", "club", "Q", {"weapon": "SCHOFIELD"})
    add_card("스코필드", "WEAPON", "blue", "spade", "K", {"weapon": "SCHOFIELD"})

    add_card("볼캐닉", "WEAPON", "blue", "club", "10", {"weapon": "VOLCANIC"})
    add_card("볼캐닉", "WEAPON", "blue", "spade", "10", {"weapon": "VOLCANIC"})

    add_card("윈체스터", "WEAPON", "blue", "spade", "8", {"weapon": "WINCHESTER"})

    random.shuffle(deck)
    return deck

ROLE_POOL = {
    4: ["SHERIFF", "OUTLAW", "OUTLAW", "RENEGADE"],
    5: ["SHERIFF", "DEPUTY", "OUTLAW", "OUTLAW", "RENEGADE"],
    6: ["SHERIFF", "DEPUTY", "OUTLAW", "OUTLAW", "OUTLAW", "RENEGADE"],
    7: ["SHERIFF", "DEPUTY", "DEPUTY", "OUTLAW", "OUTLAW", "OUTLAW", "RENEGADE"],
}

CHARACTER_POOL = [
    {"name":"WILLY_THE_KID",     "hp":4},
    {"name":"CALAMITY_JANET",    "hp":4},
    {"name":"KIT_CARLSON",       "hp":4},
    {"name":"BART_CASSIDY",      "hp":4},
    {"name":"SID_KETCHUM",       "hp":4},
    {"name":"LUCKY_DUKE",        "hp":4},
    {"name":"JOURDONNAIS",       "hp":4},
    {"name":"BLACK_JACK",        "hp":4},
    {"name":"VULTURE_SAM",       "hp":4},
    {"name":"JESSE_JONES",       "hp":4},
    {"name":"SUZY_LAFAYETTE",    "hp":4},
    {"name":"PEDRO_RAMIREZ",     "hp":4},
    {"name":"SLAB_THE_KILLER",   "hp":4},
    {"name":"ROSE_DOOLAN",       "hp":4},
    {"name":"PAUL_REGRET",       "hp":3},
    {"name":"EL_GRINGO",         "hp":3},
]

def public_state(code):
    r = rooms.get(code, {})
    host = next(
        (p for p in r.get("players", []) if p.get("sid") == r.get("host_sid")),
        None
    )
    players_pub = []
    for p in r.get("players", []):
        players_pub.append({
            "nick": p["nick"],
            "seat": p["seat"],
            "hp": p.get("hp"),
            "maxHp": p.get("max_hp"),
            "alive": p.get("alive", True),
            "connected": p.get("connected", True),
            "revealedRole": p.get("revealedRole"),
            "character": p.get("character"),
            "board": p.get("board", {}),
            "handCount": len(p.get("hand", []))
        })
    turn_seat = None
    if r.get("players") and r.get("status") == "IN_GAME":
        turn_seat = r["players"][r["turn_idx"]]["seat"]
    pending = r.get("pending") or {}
    return {
        "code": code,
        "status": r.get("status", "LOBBY"),
        "players": players_pub,
        "spectators": [
            {"nick": s["nick"]}
            for s in r.get("spectators", [])
        ],
        "turnSeat": turn_seat,
        "hostSeat": host["seat"] if host else None,
        "pending": pending.get("kind"),
        "indiansResponderSeat": next(iter(pending["queue"]), None) if pending.get("kind") == "INDIANS" else None,
        "luckyReveal": {key: pending[key] for key in ("seat", "cards", "reason", "token")}
        if pending.get("kind") == "LUCKY_REVEAL" else None,
        "beerRescue": {key: pending[key] for key in ("seat", "needed", "token")}
        if pending.get("kind") == "BEER_RESCUE" else None,
        "deckDraw": {key: pending[key] for key in ("remaining", "source", "token")}
        if pending.get("kind") == "DECK_DRAW" else None,
        "generalStore": public_general_store(r),
        "deckCount": len(r.get("deck", [])),
        "topDiscard": r.get("discard", [])[-1] if r.get("discard") else None
    }

def broadcast_state(code):
    socketio.emit("room:update", public_state(code), room=code)

def dm_hand(p, draw=None):
    payload = {"hand": p["hand"]}
    if draw:
        payload["draw"] = draw
    socketio.emit("hand:update", payload, to=p["sid"])

def dm_role(p):
    socketio.emit("secret:role", {"role": p["role"]}, to=p["sid"])

def dm_character(p):
    socketio.emit("secret:character", {"character": p["character"]}, to=p["sid"])

def get_room_by_sid(sid):
    code = player_room.get(sid)
    if not code:
        return None, None
    return code, rooms.get(code)

def get_player_by_sid(r, sid):
    for p in r["players"]:
        if p["sid"] == sid:
            return p
    return None

def alive_players(r):
    return [p for p in r["players"] if p["alive"]]

def draw_one(r):
    if not r["deck"]:

        if len(r["discard"]) <= 1:
            return None

        top_discard = r["discard"].pop()

        r["deck"] = r["discard"]
        r["discard"] = [top_discard]

        random.shuffle(r["deck"])

        announce(
            r["code"],
            f"카드 더미가 소진되어 버린 카드 {len(r['deck'])}장을 섞어 새 카드 더미를 만들었습니다."
        )

    return r["deck"].pop() if r["deck"] else None

def reveal_one(r):
    """
    카드 펼치기:
    덱 맨 위 카드 1장을 공개하고, 버린 카드 더미로 보낸다.
    """
    card = draw_one(r)
    if card:
        discard_cards(r, [card])
    return card

def reveal_for_player(r, p, reason, resume):
    if p.get("character") != "LUCKY_DUKE":
        return resume(reveal_one(r))

    cards = draw_n(r, 2)
    if len(cards) < 2:
        discard_cards(r, cards)
        return resume(cards[0] if cards else None)

    r["pending"] = {
        "kind": "LUCKY_REVEAL", "seat": p["seat"], "reason": reason,
        "cards": cards, "token": secrets.token_urlsafe(12),
        "previous": r.get("pending"), "resume": resume,
    }
    broadcast_state(r["code"])

@socketio.on("draw:lucky")
def on_lucky_reveal(data):
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME":
        return
    pending = r.get("pending") or {}
    if pending.get("kind") != "LUCKY_REVEAL" or data.get("token") != pending["token"]:
        return
    player = get_player_by_sid(r, request.sid)
    if not player or not player["alive"] or player["seat"] != pending["seat"]:
        return
    chosen = next((card for card in pending["cards"] if card["id"] == data.get("cardId")), None)
    if not chosen:
        emit("error", {"message": "펼친 두 장 중 한 장을 선택하세요."})
        return

    r["pending"] = pending["previous"]
    discard_cards(r, [card for card in pending["cards"] if card is not chosen] + [chosen])
    announce(code, f"{player['nick']} 님이 럭키 듀크 판정 카드 {chosen['rank']} {chosen['suit']}을(를) 선택했습니다.")
    pending["resume"](chosen)

def is_heart(card):
    return card and card.get("suit") == "heart"


def is_dynamite_explode(card):
    return (
        card
        and card.get("suit") == "spade"
        and card.get("rank") in ["2", "3", "4", "5", "6", "7", "8", "9"]
    )

def draw_n(r, n):
    cards = []
    for _ in range(n):
        c = draw_one(r)
        if c: cards.append(c)
    return cards

def discard_cards(r, cards):
    r["discard"].extend(cards)

def check_suzy(r, p):
    if (
        p.get("character") == "SUZY_LAFAYETTE"
        and p["alive"]
        and len(p["hand"]) == 0
    ):
        drew = draw_n(r, 1)
        if drew:
            p["hand"].extend(drew)
            dm_hand(p)
            announce(r["code"], f"{p['nick']} 수지 라파예트 능력 발동! 카드 1장 드로우")

def next_turn_index(r):
    if not r["players"]: return 0
    n = len(r["players"])
    i = (r["turn_idx"] + 1) % n
    # 죽은 플레이어는 스킵
    while not r["players"][i]["alive"]:
        i = (i + 1) % n
    return i

# ---------- 거리/무기 유틸 ----------

def ring_distance_on_alive(r, seatA, seatB):
    """사망자와 연결이 끊긴 중간 좌석을 건너뛴 원형 최단거리."""
    seats = [
        p["seat"] for p in alive_players(r)
        if p.get("connected", True) or p["seat"] in (seatA, seatB)
    ]
    if seatA not in seats or seatB not in seats:
        return 0
    n = len(seats)
    ia = seats.index(seatA)
    ib = seats.index(seatB)
    diff = abs(ia - ib)
    return min(diff, n - diff)

def weapon_range(weapon_name):
    table = {
        "Colt45": 1,
        "VOLCANIC": 1,   # (특수: 무한 뱅)
        "SCHOFIELD": 2,
        "REMINGTON": 3,
        "CARBINE": 4,
        "WINCHESTER": 5
    }
    return table.get(weapon_name or "Colt45", 1)

def has_unlimited_bang(p):
    """볼캐닉 or 윌리 더 키드(캐릭터)면 뱅 무제한"""
    if p["board"].get("weapon") == "VOLCANIC":
        return True
    if p.get("character") == "WILLY_THE_KID":
        return True
    return False

def dist_with_modifiers(r, viewer, target):
    """
    viewer가 target을 '볼 때'의 유효 거리
    - 기본: 원형 최단거리(사망자와 연결이 끊긴 중간 좌석 제외)
    - +1: target이 MUSTANG 또는 PAUL_REGRET
    - -1: viewer가 SCOPE 또는 ROSE_DOOLAN
    - 최소 1 보정
    """
    d = ring_distance_on_alive(r, viewer["seat"], target["seat"])
    # target 측 +1
    if target["board"].get("mustang"): d += 1
    if target.get("character") == "PAUL_REGRET": d += 1
    # viewer 측 -1
    if viewer["board"].get("scope"): d -= 1
    if viewer.get("character") == "ROSE_DOOLAN": d -= 1
    if d < 1: d = 1
    return d

def assign_roles(r):
    n = len(r["players"])
    pool = ROLE_POOL.get(n)
    if not pool:
        return False, "지원 인원은 4~7명입니다."
    roles = pool[:]
    random.shuffle(roles)
    for i, p in enumerate(r["players"]):
        role = roles[i]
        p["role"] = role
        p["revealedRole"] = "SHERIFF" if role == "SHERIFF" else None
    return True, None

def assign_characters_and_setup(r):
    # 플레이어 수만큼 캐릭터 무작위 샘플링(중복 없음)
    n = len(r["players"])
    if n > len(CHARACTER_POOL):
        return False, "캐릭터 풀이 부족합니다."
    chars = random.sample(CHARACTER_POOL, n)
    for i, p in enumerate(r["players"]):
        ch = chars[i]
        p["character"] = ch["name"]
        base_hp = ch["hp"]
        if p["role"] == "SHERIFF":
            base_hp += 1  # 보안관 +1
        p["max_hp"] = base_hp
        p["hp"] = base_hp
        p["hand"] = []
        p["board"] = {
            "weapon": "Colt45",   # 기본 사정거리 1
            "barrel": False,      # 술통
            "jail": False,        # 감옥에 갇힌 상태(부착됨)
            "dynamite": False,     # 다이너마이트 보유 중
            "mustang": False,    # 다른 사람이 나를 볼 때 +1
            "scope": False       # 내가 남을 볼 때 -1
        }
        p["board_cards"] = {}
        p["bang_used"] = False
        p["alive"] = True
    return True, None

def deal_initial_hands(r):
    for p in r["players"]:
        p["hand"].extend(draw_n(r, p["max_hp"]))
        dm_hand(p)

def announce(code, text):
    socketio.emit("log", {"text": text}, room=code)

def check_victory(r, alive_roles_before=None):
    """승리 조건"""
    if r["status"] != "IN_GAME":
        return False

    alive = [p for p in r["players"] if p["alive"]]

    sheriff_alive = any(p["role"] == "SHERIFF" for p in alive)
    outlaw_alive = any(p["role"] == "OUTLAW" for p in alive)
    renegade_alive = any(p["role"] == "RENEGADE" for p in alive)

    # 보안관 사망
    if not sheriff_alive:
        r["status"] = "ENDED"

        was_final_duel = (
            alive_roles_before is not None
            and sorted(alive_roles_before) == sorted(["SHERIFF", "RENEGADE"])
        )

        if len(alive) == 1 and renegade_alive and was_final_duel:
            announce(r["code"], "배신자 승리!")
        else:
            announce(r["code"], "보안관이 사망했습니다. 무법자 승리!")

        return True

    # 보안관 생존 + 무법자와 배신자 모두 제거
    if not outlaw_alive and not renegade_alive:
        r["status"] = "ENDED"
        announce(r["code"], "무법자와 배신자가 모두 제거되었습니다. 보안관 팀 승리!")
        return True

    return False

def handle_death(r, victim, alive_roles_before=None, killer=None):
    victim["alive"] = False
    victim["revealedRole"] = victim["role"]

    announce(r["code"], f"{victim['nick']} 가 제거되었습니다. 역할: {victim['role']}")

    # --- 벌쳐 샘 능력: 죽은 플레이어의 손패 + 장착 카드 획득 ---
    vulture_sam = next(
        (
            p for p in r["players"]
            if p["alive"]
            and p.get("character") == "VULTURE_SAM"
            and p["sid"] != victim["sid"]
        ),
        None
    )

    if vulture_sam:
        gained = []

        # 손패 획득
        gained.extend(victim["hand"])
        victim["hand"] = []

        gained.extend(take_board_card(victim, slot, card) for slot, card in list_board_slots(victim))

        if gained:
            vulture_sam["hand"].extend(gained)
            dm_hand(vulture_sam)
            announce(
                r["code"],
                f"{vulture_sam['nick']} 벌쳐 샘 능력 발동! "
                f"{victim['nick']}의 카드 {len(gained)}장 획득"
            )

    # --- 무법자 처치 보상 ---
    if killer and killer["alive"] and victim["role"] == "OUTLAW":
        reward = draw_n(r, 3)
        killer["hand"].extend(reward)
        dm_hand(killer)
        announce(r["code"], f"{killer['nick']} 무법자 처치! 카드 3장 획득")

    # --- 보안관이 부관 처치 패널티 ---
    if killer and killer["role"] == "SHERIFF" and victim["role"] == "DEPUTY":
        discard_cards(r, killer["hand"] + [take_board_card(killer, slot, card) for slot, card in list_board_slots(killer)])
        killer["hand"] = []
        dm_hand(killer)

        killer["board"] = {
            "weapon": "Colt45",
            "barrel": False,
            "jail": False,
            "dynamite": False,
            "mustang": False,
            "scope": False
        }

        announce(r["code"], f"{killer['nick']} 부관 오살! 모든 카드 및 장착물 제거")

    # --- 사망자 카드 정리 ---
    discard_cards(r, victim["hand"] + [take_board_card(victim, slot, card) for slot, card in list_board_slots(victim)])
    victim["hand"] = []

    victim["board"] = {
        "weapon": "Colt45",
        "barrel": False,
        "jail": False,
        "dynamite": False,
        "mustang": False,
        "scope": False
    }

    return check_victory(r, alive_roles_before)

def public_general_store(r):
    pending = r.get("pending") or {}
    if r.get("status") == "IN_GAME" and pending.get("kind") == "GENERAL_STORE":
        return {"cards": pending["cards"], "pickerSeat": pending["queue"][0]}
    return None

def finish_general_store_if_needed(r, cancel=False):
    pending = r["pending"]
    if cancel or not pending["queue"] or not pending["cards"]:
        discard_cards(r, pending["cards"])
        r["pending"] = None

def clear_pending_for_removed_player(r, seat):
    """강제 퇴장한 플레이어가 관련된 응답 대기를 정리한다."""
    pend = r.get("pending")
    if not pend:
        return
    if pend["kind"] == "BEER_RESCUE":
        previous = pend["previous"] or {}
        if r["status"] != "IN_GAME" or seat == pend["seat"]:
            r["pending"] = pend["previous"]
            clear_pending_for_removed_player(r, seat)
        elif previous.get("kind") in ("INDIANS", "GATLING"):
            previous["queue"] = [queued for queued in previous["queue"] if queued != seat]
        return
    if pend["kind"] == "KIT_DRAW":
        if r["status"] != "IN_GAME" or seat == pend["seat"]:
            r["deck"].extend(reversed(pend["cards"]))
            r["pending"] = None
        return
    if pend["kind"] == "LUCKY_REVEAL":
        previous = pend["previous"] or {}
        if r["status"] != "IN_GAME" or seat in (pend["seat"], previous.get("attacker")):
            discard_cards(r, pend["cards"])
            r["pending"] = pend["previous"] if previous.get("attacker") != seat else None
            clear_pending_for_removed_player(r, seat)
        elif previous.get("kind") == "GATLING":
            previous["queue"] = [queued for queued in previous["queue"] if queued != seat]
        return
    if pend["kind"] == "GENERAL_STORE":
        pend["queue"] = [queued for queued in pend["queue"] if queued != seat]
        finish_general_store_if_needed(
            r, cancel=r["status"] != "IN_GAME" or seat == pend["owner"]
        )
        return
    if r.get("status") != "IN_GAME":
        r["pending"] = None
        return

    kind = pend.get("kind")

    if kind in ("JESSE_DRAW", "DECK_DRAW") and r["players"][r["turn_idx"]]["seat"] == seat:
        r["pending"] = None
        return

    if kind == "ATTACK" and seat in (pend.get("attacker"), pend.get("target")):
        r["pending"] = None
        return

    if kind == "DUEL" and seat in (pend.get("a"), pend.get("b")):
        r["pending"] = None
        return

    if kind in ("INDIANS", "GATLING"):
        pend["queue"] = [queued for queued in pend.get("queue", []) if queued != seat]
        _prompt_next_in_queue(r)

# ---------- 턴 시작 훅/판정 유틸 ----------

def set_pending_duel(r, a_seat, b_seat):
    r["pending"] = {"kind":"DUEL", "a":a_seat, "b":b_seat, "turn":"b"}
    target = next(p for p in r["players"] if p["seat"] == b_seat)
    socketio.emit("prompt:respond", {"needs":"BANG"}, to=target["sid"])
    announce(r["code"], f"⚔️ 결투 시작: {r['players'][a_seat]['nick']} vs {r['players'][b_seat]['nick']}")

def step_duel(r, responder_sid, card_id=None):
    pend = r.get("pending") or {}
    if pend.get("kind") != "DUEL": return
    a = next(p for p in r["players"] if p["seat"] == pend["a"])
    b = next(p for p in r["players"] if p["seat"] == pend["b"])
    curr = a if pend["turn"] == "a" else b
    nxt  = b if curr is a else a
    # 응답자 검증
    if curr["sid"] != responder_sid:
        emit("error", {"message":"당신의 응답 차례가 아닙니다."}); return

    # BANG 카드 제출 검사
    defended = False
    if card_id:
        idx, card = ensure_has_card(curr, card_id)
        if card and can_use_as(card, "BANG", curr):
            used = curr["hand"].pop(idx)
            discard_cards(r, [used])
            dm_hand(curr)
            check_suzy(r, curr)
            defended = True

    if defended:
        # 교대
        r["pending"]["turn"] = "a" if pend["turn"] == "b" else "b"
        socketio.emit("prompt:respond", {"needs":"BANG"}, to=nxt["sid"])
        announce(r["code"], f"{curr['nick']} → BANG! (결투 계속)")
    else:
        # BANG 못 냈다 → 피해1 받고 종료
        apply_damage(r, curr, 1, source=nxt, resume=lambda ended: finish_damage_response(r, ended))

def set_pending_queue(r, kind, attacker_seat, victims, needs):
    """INDIANS/GATLING: victims는 seat 리스트"""
    r["pending"] = {"kind":kind, "attacker":attacker_seat, "queue":victims, "needs":needs}
    _prompt_next_in_queue(r)

def _prompt_next_in_queue(r):
    pend = r.get("pending") or {}
    if not pend or not pend.get("queue"):
        r["pending"] = None
        broadcast_state(r["code"])
        return

    seat = pend["queue"][0]
    target = next(p for p in r["players"] if p["seat"] == seat)

    # GATLING에서만 술통 자동 판정 먼저
    if pend["kind"] == "GATLING" and target["board"].get("barrel"):
        return reveal_for_player(r, target, "술통 · 기관총 방어", lambda card: finish_gatling_barrel(r, target, card))

    socketio.emit("prompt:respond", {"needs": pend["needs"]}, to=target["sid"])
    broadcast_state(r["code"])

def finish_gatling_barrel(r, target, card):
    pend = r["pending"]
    if check_barrel(r, target, card, "기관총"):
        pend["queue"].pop(0)
        return _prompt_next_in_queue(r)
    socketio.emit("prompt:respond", {"needs": pend["needs"]}, to=target["sid"])
    broadcast_state(r["code"])

def check_barrel(r, target, card, attack_name):
    success = is_heart(card)
    outcome = f"성공! {attack_name} 회피" if success else "실패"
    result = f"{card['rank']} {card['suit']}" if card else "판정 카드 없음"
    announce(r["code"], f"{target['nick']} : 🍺 술통 판정 {outcome} ({result})")
    return success

def finish_bang_barrel(r, attacker, target, card):
    if check_barrel(r, target, card, "뱅!"):
        r["pending"] = None
        return broadcast_state(r["code"])
    return prompt_bang_defense(r, attacker, target)

def prompt_bang_defense(r, attacker, target):
    code = r["code"]
    if target.get("character") == "JOURDONNAIS":
        card = reveal_one(r)
        if is_heart(card):
            announce(code, f"{target['nick']} 주르도네 능력 발동! 하트 판정으로 뱅 회피 ({card['rank']} {card['suit']})")
            r["pending"] = None
            return broadcast_state(code)
        if card:
            announce(code, f"{target['nick']} 주르도네 능력 실패 ({card['rank']} {card['suit']})")

    announce(code, f"{attacker['nick']} → {target['nick']} : 뱅!")
    socketio.emit("prompt:respond", {"needs": "MISSED", "count": r["pending"]["missed_needed"]}, to=target["sid"])
    broadcast_state(code)

def next_alive_right(r, seat):
    """시계 방향 다음 생존자(턴 진행용)"""
    n = len(r["players"])
    i = (seat + 1) % n
    while not r["players"][i]["alive"]:
        i = (i + 1) % n
    return i

def next_alive_left(r, seat):
    """반시계 방향(왼쪽) 생존자(다이너마이트 전달용)"""
    n = len(r["players"])
    i = (seat - 1) % n
    while not r["players"][i]["alive"]:
        i = (i - 1) % n
    return i

def apply_damage(r, target, amount, source, resume):
    needed = amount - target["hp"] + 1
    if needed > 0 and len(alive_players(r)) > 2 and sum(card["type"] == "BEER" for card in target["hand"]) >= needed:
        r["pending"] = {
            "kind": "BEER_RESCUE", "seat": target["seat"], "needed": needed,
            "token": secrets.token_urlsafe(12), "previous": r.get("pending"),
            "resume": lambda used: resume(finish_damage(r, target, amount, source, used)),
        }
        return broadcast_state(r["code"])
    return resume(finish_damage(r, target, amount, source, 0))

@socketio.on("damage:beer")
def on_beer_rescue(data):
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME":
        return
    pending = r.get("pending") or {}
    if pending.get("kind") != "BEER_RESCUE" or pending["token"] != data.get("token"):
        return
    player = get_player_by_sid(r, request.sid)
    if not player or not player["alive"] or player["seat"] != pending["seat"]:
        return

    used = []
    if data.get("use") is True and len(alive_players(r)) > 2:
        used = [card for card in player["hand"] if card["type"] == "BEER"][:pending["needed"]]
        if len(used) != pending["needed"]:
            used = []
    r["pending"] = pending["previous"]
    if used:
        for card in used:
            player["hand"].remove(card)
        discard_cards(r, used)
        dm_hand(player)
        announce(code, f"{player['nick']} 님이 맥주 {len(used)}장으로 생존했습니다.")
    pending["resume"](len(used))

def finish_damage(r, target, amount, source, beers):
    alive_roles_before = [p["role"] for p in r["players"] if p["alive"]]

    target["hp"] += beers - amount
    announce(r["code"], f"{target['nick']} 피해 {amount}! (HP {target['hp']}/{target['max_hp']})")

    if target.get("character") == "BART_CASSIDY" and target["alive"]:
        drew = draw_n(r, amount)
        target["hand"].extend(drew)
        dm_hand(target)
        announce(r["code"], f"{target['nick']} 바트 캐시디 능력 발동! 카드 {len(drew)}장 획득")

    if (
        target.get("character") == "EL_GRINGO"
        and source
        and source["alive"]
        and source.get("hand")
        and target["alive"]
    ):
        stolen_count = 0

        for _ in range(amount):
            if not source["hand"]:
                break

            i = random.randrange(len(source["hand"]))
            stolen = source["hand"].pop(i)
            target["hand"].append(stolen)
            stolen_count += 1

        dm_hand(source)
        dm_hand(target)

        if stolen_count > 0:
            announce(
                r["code"],
                f"{target['nick']} 엘 그링고 능력 발동! {source['nick']}의 손패 {stolen_count}장 획득"
            )

    if beers:
        check_suzy(r, target)
    if target["hp"] <= 0:
        return handle_death(r, target, alive_roles_before, killer=source)
        
    return False

def resolve_dynamite(r, curr, revealed, resume):
    card = take_board_card(curr, "dynamite", {"type": "DYNAMITE", "name": "다이너마이트"})
    if is_dynamite_explode(revealed):
        discard_cards(r, [card])
        announce(
            r["code"],
            f"💥 다이너마이트 폭발! {curr['nick']} 피해 3 "
            f"({revealed['rank']} {revealed['suit']})"
        )
        return apply_damage(r, curr, 3, source=None, resume=resume)

    left_idx = next_alive_left(r, curr["seat"])
    place_board_card(r["players"][left_idx], "dynamite", card)

    if revealed:
        announce(
            r["code"],
            f"🧨 다이너마이트 판정 통과 "
            f"({revealed['rank']} {revealed['suit']}) → "
            f"{r['players'][left_idx]['nick']}에게 넘어갑니다."
        )
    else:
        announce(
            r["code"],
            f"🧨 다이너마이트 판정 카드 없음 → "
            f"{r['players'][left_idx]['nick']}에게 넘어갑니다."
        )

    return resume(False)

def resolve_jail(r, curr, revealed):
    discard_cards(r, [take_board_card(curr, "jail", {"type": "JAIL", "name": "감옥"})])

    if is_heart(revealed):
        announce(
            r["code"],
            f"🔓 감옥 판정 성공! {curr['nick']} 턴 진행 "
            f"({revealed['rank']} {revealed['suit']})"
        )
        return False

    if revealed:
        announce(
            r["code"],
            f"🚫 감옥 판정 실패! {curr['nick']} 턴 스킵 "
            f"({revealed['rank']} {revealed['suit']})"
        )
    else:
        announce(
            r["code"],
            f"🚫 감옥 판정 카드 없음! {curr['nick']} 턴 스킵"
        )

    return True

def start_turn(r):
    """턴 시작: bang_used 리셋 → 다이너마이트 → 감옥 → (살아 있고 스킵이 아니면) 드로우2"""
    curr = r["players"][r["turn_idx"]]
    if not curr["alive"]:
        r["turn_idx"] = next_turn_index(r)
        return start_turn(r)

    curr["bang_used"] = False

    if curr["board"].get("dynamite"):
        return reveal_for_player(r, curr, "다이너마이트", lambda card: finish_turn_dynamite(r, curr, card))
    return start_turn_jail(r, curr)

def finish_turn_dynamite(r, curr, card):
    def resume(ended):
        if ended:
            return broadcast_state(r["code"])
        if not curr["alive"]:
            r["turn_idx"] = next_turn_index(r)
            return start_turn(r)
        return start_turn_jail(r, curr)

    return resolve_dynamite(r, curr, card, resume)

def start_turn_jail(r, curr):
    if curr["board"].get("jail"):
        return reveal_for_player(r, curr, "감옥", lambda card: finish_turn_jail(r, curr, card))
    return start_turn_draw(r, curr)

def finish_turn_jail(r, curr, card):
    if resolve_jail(r, curr, card):
        r["turn_idx"] = next_alive_right(r, r["turn_idx"])
        broadcast_state(r["code"])
        return start_turn(r)
    return start_turn_draw(r, curr)

def start_turn_draw(r, curr):
    if curr.get("character") == "JESSE_JONES" and any(
        p is not curr and p["hand"] for p in alive_players(r)
    ):
        r["pending"] = {"kind": "JESSE_DRAW"}
        broadcast_state(r["code"])
        return

    if curr.get("character") == "KIT_CARLSON":
        looked = draw_n(r, 3)
        if len(looked) == 3:
            r["pending"] = {
                "kind": "KIT_DRAW", "seat": curr["seat"], "cards": looked,
                "token": secrets.token_urlsafe(12),
            }
            broadcast_state(r["code"])
            send_kit_choice(curr, r["pending"])
            return

        curr["hand"].extend(looked)
        dm_hand(curr)
        announce(r["code"], f"{curr['nick']} 님이 카드 더미에서 {len(looked)}장을 가져왔습니다.")

        return broadcast_state(r["code"])

    begin_deck_draw(r, curr, 2)

def begin_deck_draw(r, player, remaining, drawn=0):
    from_discard = player.get("character") == "PEDRO_RAMIREZ" and drawn == 0 and r["discard"]
    if remaining > 0 and (from_discard or r["deck"] or len(r["discard"]) > 1):
        r["pending"] = {
            "kind": "DECK_DRAW", "remaining": remaining, "drawn": drawn,
            "source": "discard" if from_discard else "deck", "token": secrets.token_urlsafe(12),
        }
    else:
        r["pending"] = None
    broadcast_state(r["code"])

@socketio.on("draw:deck")
def on_deck_draw(data):
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME" or not ensure_my_turn(r, request.sid):
        return
    pending = r.get("pending") or {}
    if pending.get("kind") != "DECK_DRAW" or pending["token"] != data.get("token"):
        return

    pending["token"] = secrets.token_urlsafe(12)
    player = r["players"][r["turn_idx"]]
    source = pending["source"]
    card = r["discard"].pop() if source == "discard" and r["discard"] else draw_one(r)
    if not card:
        return begin_deck_draw(r, player, 0)

    player["hand"].append(card)
    drawn = pending["drawn"] + 1
    remaining = pending["remaining"] - 1
    if source == "discard":
        announce(code, f"{player['nick']} 님이 버린 더미에서 첫 카드를 가져왔습니다.")
    if player.get("character") == "BLACK_JACK" and drawn == 2:
        announce(code, f"{player['nick']} 블랙 잭 능력: 두 번째 카드 공개 ({card['name']} / {card['rank']} {card['suit']})")
        if card["suit"] in ("heart", "diamond"):
            remaining += 1
            announce(code, f"{player['nick']} 님이 카드 한 장을 더 뽑을 수 있습니다.")

    dm_hand(player, {"cardId": card["id"], "source": source})
    begin_deck_draw(r, player, remaining, drawn)

def send_kit_choice(player, pending):
    socketio.emit("draw:kit-choice", {
        "cards": pending["cards"], "token": pending["token"],
    }, to=player["sid"])

@socketio.on("draw:kit")
def on_kit_draw(data):
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME" or not ensure_my_turn(r, request.sid):
        return
    pending = r.get("pending") or {}
    player = r["players"][r["turn_idx"]]
    if (pending.get("kind") != "KIT_DRAW" or pending["seat"] != player["seat"]
            or data.get("token") != pending["token"]):
        return

    ids = data.get("cardIds")
    if not isinstance(ids, list) or len(ids) != 2 or any(not isinstance(value, str) for value in ids):
        emit("error", {"message": "확인한 카드 중 두 장을 선택하세요."})
        return
    chosen = [card for card in pending["cards"] if card["id"] in ids]
    if len(chosen) != 2:
        emit("error", {"message": "서로 다른 카드 두 장을 선택하세요."})
        return

    r["pending"] = None
    r["deck"].append(next(card for card in pending["cards"] if card["id"] not in ids))
    player["hand"].extend(chosen)
    dm_hand(player)
    announce(code, f"{player['nick']} 님이 키트 칼슨 능력으로 카드 두 장을 가져왔습니다.")
    broadcast_state(code)

@socketio.on("draw:jesse")
def on_jesse_draw(data):
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME" or not ensure_my_turn(r, request.sid):
        return
    if (r.get("pending") or {}).get("kind") != "JESSE_DRAW":
        return

    curr = r["players"][r["turn_idx"]]
    target_seat = data.get("targetSeat")
    if target_seat is None:
        return begin_deck_draw(r, curr, 2)
    else:
        target = next((p for p in alive_players(r) if p["seat"] == target_seat), None)
        if not target or target is curr or not target["hand"]:
            emit("error", {"message": "손패가 있는 다른 생존자를 선택하세요."})
            return

        r["pending"] = None
        curr["hand"].append(target["hand"].pop(random.randrange(len(target["hand"]))))
        dm_hand(target)
        check_suzy(r, target)
        announce(code, f"{curr['nick']} 님이 {target['nick']}의 손패에서 첫 카드를 가져왔습니다.")

    dm_hand(curr)
    begin_deck_draw(r, curr, 1, drawn=1)

def ensure_my_turn(r, sid):
    curr = r["players"][r["turn_idx"]]
    return curr["alive"] and curr["sid"] == sid

def ensure_has_card(p, card_id, ctype=None):
    for i, c in enumerate(p["hand"]):
        if c["id"] == card_id and (ctype is None or c["type"] == ctype):
            return i, c
    return None, None

def can_use_as(card, desired_type, player):
    if card["type"] == desired_type:
        return True

    if player.get("character") == "CALAMITY_JANET":
        if desired_type == "BANG" and card["type"] == "MISSED":
            return True
        if desired_type == "MISSED" and card["type"] == "BANG":
            return True

    return False

# ---------- Steal/Discard helpers (강탈/캣벌로우) ----------
def list_board_slots(p):
    # 훔치기/버리기 대상이 될 수 있는 장착물 목록(현재 켜진 것만)
    slots = []
    if p["board"].get("barrel"):  slots.append(("barrel",  {"type":"BARREL","name":"BARREL"}))
    if p["board"].get("mustang"): slots.append(("mustang", {"type":"MUSTANG","name":"MUSTANG"}))
    if p["board"].get("scope"):   slots.append(("scope",   {"type":"SCOPE","name":"SCOPE"}))
    wep = p["board"].get("weapon") or "Colt45"
    if wep and wep != "Colt45":
        slots.append(("weapon", {"type":"WEAPON","name":wep,"weapon":wep}))
    if p["board"].get("jail"):      slots.append(("jail", {"type":"JAIL","name":"JAIL"}))
    if p["board"].get("dynamite"):  slots.append(("dynamite", {"type":"DYNAMITE","name":"DYNAMITE"}))
    return slots

def place_board_card(p, slot, card):
    p["board"][slot] = card["weapon"] if slot == "weapon" else True
    p.setdefault("board_cards", {})[slot] = card

def take_board_card(p, slot, fallback):
    p["board"][slot] = "Colt45" if slot == "weapon" else False
    card = p.get("board_cards", {}).pop(slot, None)
    return card if card is not None else {"id": f"SYN-{secrets.token_hex(8)}", "rank": "?", "suit": "", **fallback}

# =========================
# 소켓 이벤트
# =========================
@socketio.on("room:create")
def on_room_create(data):
    if request.sid in player_room:
        emit("error", {"message": "이미 방에 참가 중입니다. 새로 만들려면 먼저 나가거나 새로고침하세요."})
        return

    nick = data.get("nick", "Player")
    code = gen_code()
    rooms[code] = {
        "code": code,
        "players": [{
            "sid": request.sid,
            "nick": nick,
            "seat": 0,
            "join_order": 0,
            "connected": True,
            "reconnect_token": secrets.token_urlsafe(24)
        }],
        "spectators": [],
        "host_sid": request.sid,
        "next_join_order": 1,
        "status": "LOBBY",
        "turn_idx": 0,
        "deck": [],
        "discard": [],
        "pending": None,  # 공격 등 대기 상태: {"kind":"ATTACK","attacker":seat,"target":seat}
    }
    player_room[request.sid] = code
    join_room(code)
    emit("room:created", {
        "code": code,
        "seat": 0,
        "reconnectToken": rooms[code]["players"][0]["reconnect_token"]
    })
    broadcast_state(code)

@socketio.on("room:join")
def on_room_join(data):
    if request.sid in player_room:
        emit("error", {"message": "이미 방에 참가 중입니다."})
        return

    code = (data.get("code") or "").upper()
    nick = data.get("nick", "Player")

    if code not in rooms:
        emit("error", {"message": "방이 없어요."})
        return

    r = rooms[code]

    # 게임 중이면 관전자로 입장
    if r["status"] == "IN_GAME":
        r.setdefault("spectators", []).append({
            "sid": request.sid,
            "nick": nick,
            "join_order": r["next_join_order"]
        })
        r["next_join_order"] += 1
        player_room[request.sid] = code
        join_room(code)

        emit("room:joined", {
            "code": code,
            "seat": None,
            "spectator": True
        })

        announce(code, f"{nick} 님이 관전자로 입장했습니다.")
        broadcast_state(code)
        return

    # 대기/종료 상태에서는 플레이어로 입장
    if len(r["players"]) >= 7:
        emit("error", {"message": "최대 7명까지 참여할 수 있습니다."})
        return

    if any(p["nick"] == nick for p in r["players"]):
        emit("error", {"message": "이미 사용 중인 닉네임입니다. 다른 닉네임을 입력하세요."})
        return

    seat = len(r["players"])
    r["players"].append({
        "sid": request.sid,
        "nick": nick,
        "seat": seat,
        "join_order": r["next_join_order"],
        "connected": True,
        "reconnect_token": secrets.token_urlsafe(24)
    })
    r["next_join_order"] += 1

    player_room[request.sid] = code
    join_room(code)

    emit("room:joined", {
        "code": code,
        "seat": seat,
        "spectator": False,
        "reconnectToken": r["players"][-1]["reconnect_token"]
    })

    announce(code, f"{nick} 님이 입장했습니다.")
    broadcast_state(code)

@socketio.on("room:reconnect")
def on_room_reconnect(data):
    code = (data.get("code") or "").upper()
    token = data.get("reconnectToken")
    r = rooms.get(code)

    if not r or not token:
        emit("reconnect:failed")
        return

    player = next(
        (p for p in r["players"] if p.get("reconnect_token") == token),
        None
    )

    if not player or player.get("kicked"):
        emit("reconnect:failed")
        return

    old_sid = player.get("sid")
    if player.get("connected") and old_sid != request.sid:
        # 새로고침 직후에는 새 연결이 기존 disconnect보다 먼저 도착할 수 있다.
        # 비밀 토큰이 일치하면 새 연결이 기존 연결을 안전하게 이어받는다.
        player_room.pop(old_sid, None)

    if old_sid == r.get("host_sid"):
        r["host_sid"] = request.sid

    player["sid"] = request.sid
    player["connected"] = True
    if r["host_sid"] is None:
        assign_next_host(r)
    player_room[request.sid] = code
    join_room(code)

    emit("room:reconnected", {"code": code, "seat": player["seat"]})

    if r["status"] in ("IN_GAME", "ENDED"):
        dm_hand(player)
        dm_role(player)
        dm_character(player)

    announce(code, f"{player['nick']} 님이 재접속했습니다.")
    broadcast_state(code)
    pending = r.get("pending") or {}
    if pending.get("kind") == "INDIANS" and pending["queue"][:1] == [player["seat"]]:
        _prompt_next_in_queue(r)
    elif pending.get("kind") == "KIT_DRAW" and pending["seat"] == player["seat"]:
        send_kit_choice(player, pending)

@socketio.on("game:start")
def on_game_start():
    code = player_room.get(request.sid)
    if not code: return

    r = rooms.get(code)

    if request.sid != r["host_sid"]:
        emit("error", {"message":"호스트만 시작할 수 있어요."});
        return
    
    if r["status"] == "IN_GAME":
        emit("error", {"message": "이미 게임이 진행 중입니다."})
        return

    if r.get("spectators"):
        for s in r["spectators"]:
            r["players"].append({
                "sid": s["sid"],
                "nick": s["nick"],
                "seat": len(r["players"]),
                "join_order": s["join_order"],
                "connected": True,
                "reconnect_token": secrets.token_urlsafe(24)
            })

        r["spectators"] = []

    if len(r["players"]) < 4:
        emit("error", {"message":"최소 4명이 필요합니다."})
        return

    if len(r["players"]) > 7:
        emit("error", {"message":"최대 7명까지 플레이할 수 있습니다."})
        return

    # 게임마다 플레이어 자리 배치를 무작위로 정한 뒤 좌석 번호를 다시 맞춘다.
    random.shuffle(r["players"])
    for seat, p in enumerate(r["players"]):
        p["seat"] = seat
        socketio.emit("seat:update", {
            "seat": seat,
            "reconnectToken": p["reconnect_token"]
        }, to=p["sid"])

    # 덱 생성
    r["deck"] = build_deck_basic()
    r["discard"] = []

    ok, msg = assign_roles(r)
    if not ok:
        emit("error", {"message": msg}); return
    
    ok, msg = assign_characters_and_setup(r)
    if not ok:
        emit("error", {"message": msg}); return

    # 보안관 공개 로그
    sheriff = next(p for p in r["players"] if p["role"] == "SHERIFF")
    announce(code, f"보안관은 {sheriff['nick']} 입니다. (보안관만 공개)")

    # 초기 손패는 보안관 보너스를 포함한 각 플레이어의 최대 체력만큼 지급
    deal_initial_hands(r)

    # 개인 DM: 역할/캐릭터
    for p in r["players"]:
        dm_role(p)
        dm_character(p)

    r["status"] = "IN_GAME"
    # 보안관부터 시작하고 이후 턴은 좌석 번호가 증가하는 시계방향으로 진행한다.
    r["turn_idx"] = sheriff["seat"]
    r["pending"] = None
    broadcast_state(code)
    start_turn(r)

@socketio.on("turn:end")
def on_turn_end():
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME": return
    if not ensure_my_turn(r, request.sid):
        emit("error", {"message": "당신의 턴이 아닙니다."}); return
    if r.get("pending"):
        emit("error", {"message": "대기 중인 응답이 끝나야 턴 종료가 가능합니다."}); return

    # 버리기 단계: (MVP) 손패 > HP면 뒤에서 초과분 자동 버림
    me = r["players"][r["turn_idx"]]
    limit = me["hp"]
    if len(me["hand"]) > limit:
        excess = len(me["hand"]) - limit
        auto_discard = me["hand"][-excess:]
        me["hand"] = me["hand"][:-excess]
        discard_cards(r, auto_discard)
        dm_hand(me)
        announce(code, f"{me['nick']} 손패 초과 {excess}장 자동 버림.")

    # 다음 턴
    r["turn_idx"] = next_turn_index(r)
    start_turn(r)

@socketio.on("action:play")
def on_action_play(data):
    """
    { cardId, targetSeat? }
    - BANG: targetSeat 필수, (MVP) 사정거리 1(좌우 인접)만 가능
    - BEER: 자기 HP +1 (MVP: 1:1 제한은 이후)
    - MISSED: 직접 사용 불가(응답 이벤트로만 허용)
    """
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME": return
    if not ensure_my_turn(r, request.sid):
        emit("error", {"message":"당신의 턴이 아닙니다."}); return
    if r.get("pending"):
        emit("error", {"message":"대기 중인 응답이 완료될 때까지 사용할 수 없습니다."}); return

    me = r["players"][r["turn_idx"]]
    idx, card = ensure_has_card(me, data.get("cardId"))
    if card is None:
        emit("error", {"message":"해당 카드는 손패에 없습니다."}); return

    ctype = card["type"]
    if can_use_as(card, "BANG", me):
        if me.get("bang_used") and not has_unlimited_bang(me):
            emit("error", {"message":"이 턴에는 더 이상 뱅!을 사용할 수 없습니다."}); return
        tgt_seat = data.get("targetSeat")
        if tgt_seat is None:
            emit("error", {"message":"대상을 선택하세요."}); return
        # 대상 유효성/거리(인접만)
        targets = [p for p in alive_players(r) if p["seat"] == tgt_seat]
        if not targets:
            emit("error", {"message":"대상이 유효하지 않습니다."}); return
        target = targets[0]
        # 사정거리 검증: dist_with_modifiers ≤ weapon_range
        rng = weapon_range(me["board"].get("weapon"))
        dist = dist_with_modifiers(r, me, target)
        if dist > rng:
            emit("error", {"message": "사정거리 밖입니다."}); return

        # 카드 소모 → 버림
        used = me["hand"].pop(idx)
        discard_cards(r, [used])
        dm_hand(me)

        check_suzy(r, me)

        me["bang_used"] = True
        r["pending"] = {
            "kind": "ATTACK",
            "attacker": me["seat"],
            "target": target["seat"],
            "missed_needed": 2 if me.get("character") == "SLAB_THE_KILLER" else 1,
            "missed_used": 0,
        }
        if target["board"].get("barrel"):
            return reveal_for_player(r, target, "술통 · 뱅! 방어", lambda card: finish_bang_barrel(r, me, target, card))
        return prompt_bang_defense(r, me, target)

    elif ctype == "BEER":
        # 카드 소모
        used = me["hand"].pop(idx)
        discard_cards(r, [used])
        dm_hand(me)
        # 회복
        if len(alive_players(r)) <= 2:
            announce(code, f"{me['nick']} 맥주 사용 (생존자가 두 명이면 회복 효과 없음).")
        elif me["hp"] < me["max_hp"]:
            me["hp"] += 1
            announce(code, f"{me['nick']} 맥주! (HP {me['hp']}/{me['max_hp']})")
        else:
            announce(code, f"{me['nick']} 맥주 사용(이미 최대 체력).")
        broadcast_state(code)

    elif ctype == "STAGECOACH":
        used = me["hand"].pop(idx)
        discard_cards(r, [used])

        drew = draw_n(r, 2)
        me["hand"].extend(drew)

        dm_hand(me)
        announce(code, f"{me['nick']} 역마차! 카드 2장을 가져옵니다.")
        broadcast_state(code)

    elif ctype == "WELLS_FARGO":
        used = me["hand"].pop(idx)
        discard_cards(r, [used])

        drew = draw_n(r, 3)
        me["hand"].extend(drew)

        dm_hand(me)
        announce(code, f"{me['nick']} 웰스 파고 은행! 카드 3장을 가져옵니다.")
        broadcast_state(code)

    elif ctype == "SALOON":
        used = me["hand"].pop(idx)
        discard_cards(r, [used])
        dm_hand(me)

        healed = []

        for p in alive_players(r):
            if p["hp"] < p["max_hp"]:
                p["hp"] += 1
                healed.append(p["nick"])

        if healed:
            announce(code, f"{me['nick']} 주점! 회복: {', '.join(healed)}")
        else:
            announce(code, f"{me['nick']} 주점! 회복할 플레이어가 없습니다.")

        broadcast_state(code)

    elif ctype == "GENERAL_STORE":
        used = me["hand"].pop(idx)
        opened = draw_n(r, len(alive_players(r)))
        discard_cards(r, [used])
        dm_hand(me)

        players = r["players"]
        start = r["turn_idx"]
        ordered = players[start:] + players[:start]
        r["pending"] = {
            "kind": "GENERAL_STORE",
            "owner": me["seat"],
            "queue": [p["seat"] for p in ordered if p["alive"]],
            "cards": opened,
        }
        announce(code, f"{me['nick']} 잡화점! 시계방향으로 공개 카드를 선택합니다.")
        finish_general_store_if_needed(r)
        broadcast_state(code)

    elif ctype in ("PANIC", "CATBALOU"):
        target = next((p for p in alive_players(r) if p is not me and p["seat"] == data.get("targetSeat")), None)
        if not target:
            emit("error", {"message": "다른 생존자를 선택하세요."})
            return
        if ctype == "PANIC" and dist_with_modifiers(r, me, target) > 1:
            emit("error", {"message": "강탈은 거리 1에서만 사용할 수 있습니다."})
            return

        slot = data.get("targetSlot")
        if slot == "hand":
            if not target["hand"]:
                emit("error", {"message": "대상의 손패가 비어 있습니다."})
                return
            selected = target["hand"].pop(random.randrange(len(target["hand"])))
            label = "손패 1장"
        else:
            option = next((option for option in list_board_slots(target) if option[0] == slot), None)
            if not option:
                emit("error", {"message": "대상의 손패 또는 앞에 놓인 카드 한 장을 선택하세요."})
                return
            selected = take_board_card(target, *option)
            label = selected["name"]

        discard_cards(r, [me["hand"].pop(idx)])
        if ctype == "PANIC":
            me["hand"].append(selected)
            announce(code, f"{me['nick']} ▶ {target['nick']} : 강탈! ({label} 가져옴)")
        else:
            discard_cards(r, [selected])
            announce(code, f"{me['nick']} ▶ {target['nick']} : 캣 벌로우 ({label} 버림)")
        if slot == "hand":
            dm_hand(target)
            check_suzy(r, target)
        dm_hand(me)
        broadcast_state(code)

    elif ctype == "DUEL":
        tgt_seat = data.get("targetSeat")
        if tgt_seat is None:
            emit("error", {"message":"결투 대상이 필요합니다."}); return
        targets = [p for p in alive_players(r) if p["seat"] == tgt_seat]
        if not targets:
            emit("error", {"message":"대상이 유효하지 않습니다."}); return
        target = targets[0]
        # 카드 소모 → 버림
        used = me["hand"].pop(idx); discard_cards(r, [used]); dm_hand(me)
        set_pending_duel(r, me["seat"], target["seat"])
        broadcast_state(code)

    elif ctype == "INDIANS":
        used = me["hand"].pop(idx); discard_cards(r, [used]); dm_hand(me)
        victims = [p["seat"] for p in alive_players(r) if p is not me]
        announce(code, f"{me['nick']} ▶ 인디언! (다른 생존자는 뱅!으로 응수하거나 피해 1)")
        set_pending_queue(r, "INDIANS", me["seat"], victims, "BANG")
        broadcast_state(code)

    elif ctype == "GATLING":
        # 나 외 전원에게 MISS 요구 (술통 가능)
        used = me["hand"].pop(idx); discard_cards(r, [used]); dm_hand(me)
        victims = [p["seat"] for p in alive_players(r) if p["sid"] != me["sid"]]
        set_pending_queue(r, "GATLING", me["seat"], victims, "MISSED")
        announce(code, f"{me['nick']} ▶ 기관총! (모두 Missed!로 막거나 피해 1)")
        broadcast_state(code)

    elif ctype == "WEAPON":
        weapon = (card.get("weapon") or "").upper()
        if weapon not in ("VOLCANIC","SCHOFIELD","REMINGTON","CARBINE","WINCHESTER"):
            emit("error", {"message":"알 수 없는 무기입니다."}); return
        used = me["hand"].pop(idx)
        dm_hand(me)
        old = me["board"].get("weapon") or "Colt45"
        if old != "Colt45":
            discard_cards(r, [take_board_card(me, "weapon", {"type": "WEAPON", "name": old, "weapon": old})])
        place_board_card(me, "weapon", used)
        announce(code, f"{me['nick']} 🔫 무기 교체: {old} → {weapon}")
        broadcast_state(code)

    elif ctype == "MUSTANG":
        if me["board"].get("mustang"):
            emit("error", {"message":"이미 야생마를 장착했습니다."}); return
        used = me["hand"].pop(idx)
        dm_hand(me)
        place_board_card(me, "mustang", used)
        announce(code, f"{me['nick']} 🐎 야생마 장착(+1 상대가 나를 볼 때 거리)")
        broadcast_state(code)

    elif ctype == "SCOPE":
        if me["board"].get("scope"):
            emit("error", {"message":"이미 조준경을 장착했습니다."}); return
        used = me["hand"].pop(idx)
        dm_hand(me)
        place_board_card(me, "scope", used)
        announce(code, f"{me['nick']} 🔭 조준경 장착(-1 내가 남을 볼 때 거리)")
        broadcast_state(code)

    elif ctype == "BARREL":
        # 자기 앞에 술통 장착(중복 금지)
        if me["board"].get("barrel"):
            emit("error", {"message":"이미 술통을 장착 중입니다."}); return
        used = me["hand"].pop(idx)
        dm_hand(me)
        place_board_card(me, "barrel", used)
        announce(code, f"{me['nick']} 🍺 술통 장착.")
        broadcast_state(code)

    elif ctype == "JAIL":
        tgt_seat = data.get("targetSeat")
        if tgt_seat is None:
            emit("error", {"message":"감옥 대상이 필요합니다."}); return
        targets = [p for p in alive_players(r) if p["seat"] == tgt_seat]
        if not targets:
            emit("error", {"message":"대상이 유효하지 않습니다."}); return
        target = targets[0]
        if target["role"] == "SHERIFF":
            emit("error", {"message":"보안관에게는 감옥을 쓸 수 없습니다."}); return
        if target["board"].get("jail"):
            emit("error", {"message":"해당 대상은 이미 감옥에 있습니다."}); return
        
        used = me["hand"].pop(idx)
        dm_hand(me)
        place_board_card(target, "jail", used)
        announce(code, f"{target['nick']} 🔒 감옥에 수감되었습니다. (턴 시작 시 판정)")
        broadcast_state(code)

    elif ctype == "DYNAMITE":
        # 방 전체에 이미 다이너마이트가 있는지 체크
        if any(p["board"].get("dynamite") for p in r["players"] if p["alive"]):
            emit("error", {"message":"이미 다이너마이트가 테이블에 있습니다."}); return
        used = me["hand"].pop(idx)
        dm_hand(me)
        place_board_card(me, "dynamite", used)
        announce(code, f"{me['nick']} 🧨 다이너마이트를 내려놓았습니다. (다음 내 턴부터 판정)")
        broadcast_state(code)

    elif ctype == "MISSED":
        emit("error", {"message":"빗나감!은 방어 응답으로만 사용할 수 있습니다."})
        return

    else:
        emit("error", {"message":"아직 구현되지 않은 카드입니다."})
        return
    
@socketio.on("character:sid_ketchum")
def on_sid_ketchum(data):
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME":
        return

    me = get_player_by_sid(r, request.sid)
    if not me or not me["alive"]:
        return

    if me.get("character") != "SID_KETCHUM":
        emit("error", {"message": "시드 케첨만 사용할 수 있는 능력입니다."})
        return

    if me["hp"] >= me["max_hp"]:
        emit("error", {"message": "이미 최대 체력입니다."})
        return

    card_ids = data.get("cardIds") or []

    if len(card_ids) != 2:
        emit("error", {"message": "카드 2장을 선택해야 합니다."})
        return

    removed = []

    for card_id in card_ids:
        idx, card = ensure_has_card(me, card_id)
        if not card:
            emit("error", {"message": "선택한 카드가 손패에 없습니다."})
            return
        removed.append((idx, card))

    for idx, card in sorted(removed, reverse=True):
        used = me["hand"].pop(idx)
        discard_cards(r, [used])

    me["hp"] += 1
    dm_hand(me)

    announce(code, f"{me['nick']} 시드 케첨 능력 발동! 카드 2장을 버리고 체력 1 회복")
    broadcast_state(code)

@socketio.on("player:kick")
def on_player_kick(data):
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME":
        return

    if request.sid != r.get("host_sid"):
        emit("error", {"message": "호스트만 강제 퇴장시킬 수 있습니다."})
        return

    target_seat = data.get("targetSeat")
    target = next(
        (p for p in r["players"] if p["seat"] == target_seat),
        None
    )

    if not target or not target["alive"]:
        emit("error", {"message": "강제 퇴장 대상이 유효하지 않습니다."})
        return

    if target["sid"] == request.sid:
        emit("error", {"message": "호스트 자신은 강제 퇴장시킬 수 없습니다."})
        return

    target["kicked"] = True
    target["connected"] = False
    target["reconnect_token"] = None
    alive_roles_before = [p["role"] for p in r["players"] if p["alive"]]

    announce(code, f"{target['nick']} 님이 호스트에 의해 강제 퇴장되었습니다.")
    ended = handle_death(r, target, alive_roles_before, killer=None)
    dm_hand(target)
    socketio.emit("player:kicked", to=target["sid"])
    clear_pending_for_removed_player(r, target["seat"])

    if (not ended and r["players"][r["turn_idx"]] is target
            and (r.get("pending") or {}).get("kind") != "BEER_RESCUE"):
        r["turn_idx"] = next_turn_index(r)
        start_turn(r)

    broadcast_state(code)

@socketio.on("action:respond")
def on_action_respond(data):
    """
    방어/응답 처리:
    - ATTACK: MISSED 제출 또는 포기
    - DUEL: BANG 제출 또는 포기
    - INDIANS: BANG 제출 또는 포기
    - GATLING: MISSED 제출 또는 포기
    """
    code, r = get_room_by_sid(request.sid)
    if not r or r["status"] != "IN_GAME": 
        return
    
    pend = r.get("pending")
    if not pend:
        emit("error", {"message":"대기 중인 응답이 없습니다."})
        return

    kind = pend.get("kind")
    card_id = data.get("cardId")

    if kind == "GENERAL_STORE":
        player = get_player_by_sid(r, request.sid)
        if not player or not player["alive"] or player["seat"] != pend["queue"][0]:
            emit("error", {"message": "잡화점 카드를 선택할 차례가 아닙니다."})
            return
        for index, card in enumerate(pend["cards"]):
            if card["id"] == card_id:
                player["hand"].append(pend["cards"].pop(index))
                pend["queue"].pop(0)
                finish_general_store_if_needed(r)
                dm_hand(player)
                announce(code, f"{player['nick']} 님이 잡화점에서 {card['name']} 카드를 골랐습니다.")
                broadcast_state(code)
                return
        emit("error", {"message": "남아 있는 공개 카드 중 하나를 선택하세요."})
        return

    # 1. 일반 공격 / 뱅 / 기관총류 단일 공격 응답
    if kind == "ATTACK":
        target_seat = pend["target"]
        target = next((p for p in r["players"] if p["seat"] == target_seat), None)

        if not target or target["sid"] != request.sid:
            emit("error", {"message": "당신에게 온 공격 응답이 아닙니다."})
            return
        
        defended = False

        missed_needed = pend.get("missed_needed", 1)
        missed_used = pend.get("missed_used", 0)

        if card_id:
            idx, card = ensure_has_card(target, card_id)

            if card and can_use_as(card, "MISSED", target):
                used = target["hand"].pop(idx)
                discard_cards(r, [used])
                dm_hand(target)
                check_suzy(r, target)

                missed_used += 1
                pend["missed_used"] = missed_used

                announce(
                    code,
                    f"{target['nick']} 이(가) 빗나감! 제출 "
                    f"({missed_used}/{missed_needed})"
                )

        attacker = next((p for p in r["players"] if p["seat"] == pend["attacker"]), None)

        if missed_used >= missed_needed:
            announce(code, f"{target['nick']} 이(가) 공격 방어에 성공했습니다.")
            r["pending"] = None
            broadcast_state(code)
            return

        if card_id:
            socketio.emit(
                "prompt:respond",
                {"needs": "MISSED", "count": missed_needed - missed_used},
                to=target["sid"]
            )
            broadcast_state(code)
            return

        return apply_damage(r, target, 1, source=attacker, resume=lambda ended: finish_damage_response(r, ended))
    
    # 2. 결투 응답
    if kind == "DUEL":
        step_duel(r, request.sid, card_id)
        return
    
    # 3. 인디언 / 기관총 응답
    if kind in ("INDIANS", "GATLING"):
        needs = pend.get("needs")

        if not pend.get("queue"):
            r["pending"] = None
            broadcast_state(code)
            return
        
        seat = pend["queue"][0]
        victim = next((p for p in r["players"] if p["seat"] == seat), None)

        if not victim or victim["sid"] != request.sid:
            emit("error", {"message": "당신 차례의 응답이 아닙니다."})
            return

        defended = False

        if card_id:
            want = "BANG" if needs == "BANG" else "MISSED"
            idx, card = ensure_has_card(victim, card_id)
            if card and can_use_as(card, want, victim):
                used = victim["hand"].pop(idx)
                discard_cards(r, [used])
                dm_hand(victim)
                check_suzy(r, victim)
                defended = True

        if defended:
            announce(code, f"{victim['nick']} : {needs} 제출로 방어.")
            return finish_queue_damage(r, False)
        return apply_damage(r, victim, 1, source=None, resume=lambda ended: finish_queue_damage(r, ended))
    
    emit("error", {"message": "알 수 없는 응답 상태입니다."})

def finish_damage_response(r, ended):
    r["pending"] = None
    if not ended and not r["players"][r["turn_idx"]]["alive"]:
        r["turn_idx"] = next_turn_index(r)
        return start_turn(r)
    broadcast_state(r["code"])

def finish_queue_damage(r, ended):
    if ended or not r["players"][r["turn_idx"]]["alive"]:
        return finish_damage_response(r, ended)
    r["pending"]["queue"].pop(0)
    _prompt_next_in_queue(r)

@socketio.on("chat:send")
def on_chat_send(data):
    code, r = get_room_by_sid(request.sid)
    if not r:
        return
    member = next(
        (p for p in r["players"] + r.get("spectators", []) if p["sid"] == request.sid),
        None
    )
    if member:
        socketio.emit("chat:append", {"nick": member["nick"], "text": data.get("text", "")}, room=code)

def assign_next_host(r):
    candidates = (
        p for p in r["players"]
        if p["connected"] and not p.get("kicked")
        and (r["status"] != "IN_GAME" or p["alive"])
    )
    host = min(candidates, key=lambda p: p["join_order"], default=None)
    r["host_sid"] = host["sid"] if host else None
    if host:
        announce(r["code"], f"{host['nick']} 님이 새 호스트가 되었습니다.")

@socketio.on("disconnect")
def on_disconnect():
    code = player_room.pop(request.sid, None)
    r = rooms.get(code)
    if not r:
        return
    pidx = next((i for i,p in enumerate(r["players"]) if p["sid"]==request.sid), None)

    if pidx is not None:
        player = r["players"][pidx]
        nick = player["nick"]

        # 로비에서는 완전 제거한다.
        if r["status"] == "LOBBY":
            r["players"].pop(pidx)
            for seat, remaining in enumerate(r["players"]):
                if remaining["seat"] != seat:
                    remaining["seat"] = seat
                    socketio.emit("seat:update", {"seat": seat}, to=remaining["sid"])

            announce(code, f"{nick} 님이 나갔습니다.")
        else:
            # 게임 중에는 자리를 보존해 같은 브라우저가 재접속할 수 있게 한다.
            player["connected"] = False
            if not player.get("kicked"):
                announce(code, f"{nick} 님의 연결이 끊겼습니다. 재접속을 기다립니다.")

        if request.sid == r["host_sid"]:
            assign_next_host(r)
        if not r["players"]:
            rooms.pop(code, None)
        else:
            broadcast_state(code)
        return

    # 관전자는 재접속 대상 플레이어가 아니므로 연결 종료 시 목록에서 제거한다.
    spectator = next(
        (s for s in r.get("spectators", []) if s["sid"] == request.sid),
        None
    )
    if spectator:
        r["spectators"].remove(spectator)
        broadcast_state(code)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5173))
    socketio.run(app, host="0.0.0.0", port=port)
