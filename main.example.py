import os
import random

from cg.api import AreaType, Card, CardType, Observation, OptionType, Pokemon, SelectContext, all_attack, all_card_data, search_begin, search_end, search_step, to_observation_class
from collections import defaultdict
from tracker import Tracker


all_card = all_card_data()
card_table = {c.cardId: c for c in all_card}
attack_table = {a.attackId: a for a in all_attack()}
pokemon_max_energy = {}
for c in all_card:
    if c.attacks:
        costs = [len(attack_table[aid].energies) for aid in c.attacks if aid in attack_table]
        if costs:
            pokemon_max_energy[c.cardId] = max(costs)
tracker = Tracker()

PECHARUNT_EX = 141
PECHARUNT = 230
TOXEL = 833
TOXTRICITY = 834
BRUTE_BONNET = 986
FEZANDIPITI_EX = 140
MEGA_ABSOL_EX = 687
YVELTAL_EX = 1062
MUNKIDORI = 112
BUDDY_BUDDY_POFFIN = 1086
ENERGY_RECYCLER = 1139
ENERGY_SWITCH = 1116
NIGHT_STRETCHER = 1097
POKE_PAD = 1152
POKEGEAR = 1122
ULTRA_BALL = 1121
UNFAIR_STAMP = 1080
PERILOUS_JUNGLE = 1243
RISKY_RUINS = 1260
BOSS_ORDERS = 1182
LILLIE = 1227
PETREL = 1219
AIR_BALLOON = 1174
DARK_ENERGY = 7
KO_ATTACKERS = [BRUTE_BONNET, MEGA_ABSOL_EX, YVELTAL_EX, PECHARUNT_EX]

def max_energy_needed(pokemon_id):
    if pokemon_id == MUNKIDORI:
        return 1
    return pokemon_max_energy.get(pokemon_id, 0)

def get_attack_damage(attacker_id, op_damage_counters, prizes_taken):
    if attacker_id == BRUTE_BONNET:
        return 50 + 50 * op_damage_counters
    data = card_table.get(attacker_id)
    if data and data.attacks:
        attack = attack_table.get(data.attacks[0])
        if attack:
            if attacker_id == PECHARUNT_EX:
                return 60 * prizes_taken
            return attack.damage
    return 0

def ko_target(my_state, op_state, op_damage_counters):
    if not op_state.active or op_state.active[0] is None:
        return None, None
    prizes_taken = 6 - len(my_state.prize)
    op_hp = op_state.active[0].hp
    for attacker_id in KO_ATTACKERS:
        damage = get_attack_damage(attacker_id, op_damage_counters, prizes_taken)
        if damage < op_hp:
            continue
        in_active = my_state.active and my_state.active[0] is not None and my_state.active[0].id == attacker_id
        if in_active:
            return attacker_id, 'active'
        if any(p.id == attacker_id for p in my_state.bench):
            return attacker_id, 'bench'
        if any(c.id == attacker_id for c in (my_state.hand or [])):
            return attacker_id, 'hand'
        return attacker_id, 'deck'
    return None, None

def read_deck_csv():
    file_path = "deck.csv"
    if not os.path.exists(file_path):
        file_path = "/kaggle_simulations/agent/" + file_path
    with open(file_path, "r") as file:
        csv = file.read().strip().split(",")
    return [int(x.strip()) for x in csv]

def get_card(obs: Observation, area: AreaType, index: int, player_index: int):
    ps = obs.current.players[player_index]
    match area:
        case AreaType.DECK:
            return obs.select.deck[index]
        case AreaType.HAND:
            return ps.hand[index]
        case AreaType.DISCARD:
            return ps.discard[index]
        case AreaType.ACTIVE:
            return ps.active[index]
        case AreaType.BENCH:
            return ps.bench[index]
        case AreaType.PRIZE:
            return ps.prize[index]
        case AreaType.STADIUM:
            return obs.current.stadium[index]
        case AreaType.LOOKING:
            return obs.current.looking[index]
        case _:
            return None
        
def resolve_to_main(search_state, max_depth=10):
    for _ in range(max_depth):
        obs = search_state.observation
        if obs.current.result >= 0:
            break
        if obs.select is not None and obs.select.context == SelectContext.MAIN:
            break
        n = len(obs.select.option)
        mc = obs.select.maxCount
        choice = list(range(min(mc, n)))
        search_state = search_step(search_state.searchId, choice)
    return search_state

def fill_deck_filler(deck, count):
    non_energy = [c for c in deck if c != DARK_ENERGY]
    if not non_energy:
        return deck[:count]
    return [non_energy[i % len(non_energy)] for i in range(count)]

def search_best(obs, tracker, deck):
    """Try each legal MAIN action 2-ply ahead and pick the best"""
    state = obs.current
    my_index = state.yourIndex

    opponent_active = []
    active = state.players[1 - my_index].active
    if len(active) > 0 and active[0] is None:
        opponent_active = [PECHARUNT]

    search_state = search_begin(
        obs,
        your_deck=random.sample(deck, state.players[my_index].deckCount),
        your_prize=random.sample(deck, len(state.players[my_index].prize)),
        opponent_deck=fill_deck_filler(deck, state.players[1 - my_index].deckCount),
        opponent_prize=fill_deck_filler(deck, len(state.players[1 - my_index].prize)),
        opponent_hand=tracker.predict_hand(deck, state.players[1 - my_index].handCount),
        opponent_active=opponent_active,
    )
    n_options = len(obs.select.option)
    best_score = -999999
    best_indices = list(range(obs.select.maxCount))

    from itertools import combinations
    option_indices = list(range(n_options))
    op_prize = len(state.players[1 - my_index].prize)
    for combo in combinations(option_indices, obs.select.maxCount):
        next_state = search_step(search_state.searchId, list(combo))
        next_state = resolve_to_main(next_state)
        next_obs = next_state.observation

        if next_obs.current.result >= 0:
            score = 1 if next_obs.current.result == my_index else -1
        else:
            s = next_obs.current
            my = s.players[my_index]
            op = s.players[1 - my_index]
            my_new_prize = len(my.prize)
            op_new_prize = len(op.prize)
            score = (
                (op_new_prize - my_new_prize) * 200
                + (100 if op.poisoned else 0)
                - (50 if my.poisoned else 0)
                + sum(len(p.energies) * 25 for p in my.bench)
                + (len(my.active[0].energies) * 30 if my.active and my.active[0] else 0)
                + len(my.bench) * 20
                - len(op.bench) * 10
            )
            if op_new_prize < op_prize:
                score += 3000  # we took a prize (KO)

        if score > best_score:
            best_score = score
            best_indices = list(combo)
    search_end()
    return best_indices

def agent(obs_dict: dict):
    obs = to_observation_class(obs_dict)
    if obs.select == None:
        return read_deck_csv()
    tracker.update(obs)

    if obs.select is not None and obs.select.context == SelectContext.MAIN:
        return search_best(obs, tracker, read_deck_csv())

    state = obs.current
    select = obs.select
    context = select.context
    my_index = state.yourIndex
    my_state = state.players[my_index]
    op_state = state.players[1 - my_index]
    op_prize = len(op_state.prize)

    field_counts = defaultdict(int)
    field_hand_counts = defaultdict(int)
    energy_count = 0

    op_active_hp = 10000
    op_damage_counters = 0
    if op_state.active and op_state.active[0] is not None:
        op_active_hp = op_state.active[0].hp
        op_damage_counters = (op_state.active[0].maxHp - op_state.active[0].hp) // 10

    ko_id, ko_status = ko_target(my_state, op_state, op_damage_counters)
    is_early = state.turn is not None and state.turn <= 4

    for p in my_state.active:
        if p is None:
            continue
        field_counts[p.id] += 1
        field_hand_counts[p.id] += 1
        energy_count += len(p.energies)

    for p in my_state.bench:
        field_counts[p.id] += 1
        field_hand_counts[p.id] += 1
        energy_count += len(p.energies)

    scores = []
    for o in select.option:
        score = 0

        if o.type == OptionType.END:
            score = -1000

        elif o.type == OptionType.ATTACK:
            attack_info = next((a for a in all_attack() if a.attackId == o.attackId), None)
            if attack_info:
                score = attack_info.damage
            if attack_info and "Poison" in (attack_info.name + attack_info.text):
                score = max(score, 600)
            attacker = my_state.active[0] if my_state.active and my_state.active[0] is not None else None
            if attacker is not None:
                if attacker.id == BRUTE_BONNET:
                    if attack_info and "Poison" in attack_info.name:
                        score = 700
                    elif attack_info and attack_info.damage > 0:
                        real_damage = 50 + 50 * op_damage_counters
                        score = real_damage 
                elif attacker.id == PECHARUNT:
                    score = 800
                elif attacker.id == PECHARUNT_EX:
                    score = 60 * (6 - len(my_state.prize))
                elif attacker.id == MEGA_ABSOL_EX:
                    score = max(score, 800)  # reveal hand + discard + big damage
                elif attacker.id == YVELTAL_EX:
                    score = 500
                elif attacker.id == TOXTRICITY:
                    score = 400
                elif attacker.id == MUNKIDORI:
                    score = 300

            if attacker.id == ko_id:
                score += 5000
            if attacker.id == PECHARUNT and is_early:
                score += 2000

        elif o.type == OptionType.PLAY:
            c = get_card(obs, AreaType.HAND, o.index, my_index)
            data = card_table[c.id]
            if data.cardType == CardType.POKEMON:
                score = 600
                if c.id == ko_id:
                    score += 2000
                elif c.id in (PECHARUNT_EX, MEGA_ABSOL_EX):
                    score -= 200  # minimize EX/Mega bench unless KO target
            if data.basic and len(my_state.bench) < 5:
                if field_counts[c.id] < 2:
                    score += 200
            elif data.cardType == CardType.SUPPORTER:
                if state.supporterPlayed:
                    score = -1
                else:
                    score = 500
            elif data.cardType == CardType.ITEM:
                score = 400
                if c.id == BUDDY_BUDDY_POFFIN:
                    total_basics = field_counts.get(PECHARUNT, 0) + field_counts.get(TOXEL, 0)
                    if total_basics < 3 and len(my_state.bench) < 5:
                        score = 800
                    has_toxtricity = any(hc.id == TOXTRICITY for hc in (my_state.hand or []))
                    has_toxel = field_counts.get(TOXEL, 0) > 0
                    if has_toxtricity and not has_toxel:
                        score = 900
                elif c.id == AIR_BALLOON:
                    score = 350
                elif c.id == ENERGY_SWITCH:
                    score = 400
                    munkidori_on_bench = any(p.id == MUNKIDORI for p in my_state.bench)
                    munkidori_needs_energy = any(
                        len(p.energies) < 1 for p in my_state.bench if p.id == MUNKIDORI
                    )
                    if munkidori_on_bench and munkidori_needs_energy:
                        score = 900
                elif c.id == UNFAIR_STAMP:
                    if len(my_state.prize) >= len(op_state.prize) + 2:
                        score = 600
                    else:
                        score = 200
                elif c.id == BOSS_ORDERS:
                    score = 600
                    if my_state.active and my_state.active[0] is not None:
                        pecharunt_ready = (
                            my_state.active[0].id == PECHARUNT
                            and len(my_state.active[0].energies) >= 2
                        )
                        if pecharunt_ready:
                            score = 900  # boss + poison retreat lock combo
                elif c.id == NIGHT_STRETCHER:
                    score = 500
                elif c.id == ULTRA_BALL:
                    score = 450
                    if ko_id and ko_status in ('deck', 'hand'):
                        score = 900
                elif c.id == ENERGY_RECYCLER:
                    discard_energy = sum(1 for c in my_state.discard if card_table[c.id].cardType == CardType.BASIC_ENERGY)
                    if discard_energy >= 2 and energy_count < 5:
                        score = 700
                    else:
                        score = 100
                else:
                    score = 500
            elif data.cardType == CardType.STADIUM:
                same_stadium = any(s.id == c.id for s in state.stadium)
                if same_stadium:
                    score = -1
                else:
                    score = 300
            elif data.cardType == CardType.TOOL:
                score = 200

        elif o.type == OptionType.ATTACH:
            target = get_card(obs, o.inPlayArea, o.inPlayIndex, my_index)
            score = 500
            if len(target.energies) == 0:
                score += 200
            if o.inPlayArea == AreaType.ACTIVE:
                score += 100
            needed = max_energy_needed(target.id)
            if needed > 0 and len(target.energies) >= needed:
                score -= 300  # already has enough energy

        elif o.type == OptionType.EVOLVE:
            score = 800

        elif o.type == OptionType.RETREAT:
            score = 100
            if my_state.active and my_state.active[0] is not None:
                active = my_state.active[0]
                hp_pct = active.hp / active.maxHp
                if ko_id and ko_status == 'bench' and my_state.active[0].id != ko_id:
                    score = 3000  # retreat to bring KO attacker to active
                elif hp_pct > 0.5:
                    score = -1
                if active.id == PECHARUNT:
                    score = -1

        elif o.type == OptionType.ABILITY:
            c = get_card(obs, o.area, o.index, my_index)
            if c is not None and c.id == TOXTRICITY:
                score = 700
                has_munkidori = field_counts.get(MUNKIDORI, 0) > 0
                has_brute_bonnet = field_counts.get(BRUTE_BONNET, 0) > 0
                if has_munkidori or has_brute_bonnet:
                    score += 300
                bench_needs_energy = any(
                    len(p.energies) < max_energy_needed(p.id)
                    for p in my_state.bench
                )
                if not bench_needs_energy:
                    score -= 300  # already enough energy on bench
                elif my_state.deckCount > 0:
                    score += 200
            elif c is not None and c.id == PECHARUNT_EX:
                score = 900
            elif c is not None and c.id == MUNKIDORI:
                score = 500
            else:
                score = 350

        elif o.type == OptionType.CARD:
            c = get_card(obs, o.area, o.index, o.playerIndex)
            if c is not None:
                data = card_table[c.id]
                if context in (SelectContext.TO_BENCH, SelectContext.TO_HAND):
                    if data.cardType == CardType.POKEMON and data.basic:
                        score = 500
                    elif data.cardType == CardType.POKEMON:
                        score = 300
                    else:
                        score = 100
                    if c.id == ko_id:
                        score += 2000
                    elif c.id in (PECHARUNT, TOXEL, MUNKIDORI):
                        score += 200
                    elif c.id in (PECHARUNT_EX, TOXTRICITY):
                        score += 400
                    if c.id in (PECHARUNT_EX, MEGA_ABSOL_EX) and c.id != ko_id:
                        score -= 300  # 2-prize liability penalty unless KO target
                elif context == SelectContext.DISCARD:
                    if data.cardType == CardType.BASIC_ENERGY:
                        score = 300
                    else:
                        score = -100
                elif context in (SelectContext.SWITCH, SelectContext.TO_ACTIVE):
                    energies = c.energies if isinstance(c, Pokemon) else []
                    score = len(energies) * 100
                elif context == SelectContext.ATTACH_FROM:
                    if isinstance(c, Pokemon):
                        needed = max_energy_needed(c.id)
                        current = len(c.energies)
                        if needed > 0 and current > needed:
                            score = 500  # has spare energy
                        elif current == 1 and c.id == PECHARUNT:
                            score = -300  # don't strand Pecharunt
                        else:
                            score = -100
                    else:
                        score = -1
                elif context == SelectContext.ATTACH_TO:
                    if isinstance(c, Pokemon):
                        needed = max_energy_needed(c.id)
                        current = len(c.energies)
                        if c.id == MUNKIDORI and current < 1:
                            score = 1000  # Munkidori needs 1 energy for ability
                        elif needed > 0 and current >= needed:
                            score = 100  # already has enough energy
                        else:
                            score = 500  # needs more energy
                    else:
                        score = -1
        elif o.type == OptionType.NUMBER:
            score = o.number

        elif o.type == OptionType.SKILL:
            score = 0

        elif o.type == OptionType.SPECIAL_CONDITION:
            score = 0

        elif o.type == OptionType.YES:
            score = 1

        elif o.type == OptionType.NO:
            score = -1



        scores.append(score)

    desc_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    return desc_indices[:select.maxCount]




