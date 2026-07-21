"""
UNO Game Engine - Core Logic Module
Provides complete implementation of official UNO rules, card deck, player state,
and game state management for LAN multiplayer.
"""

import random
from typing import List, Dict, Optional, Tuple, Any

COLORS = ['red', 'blue', 'green', 'yellow']
SPECIAL_TYPES = ['skip', 'reverse', 'draw_two']
WILD_TYPES = ['wild', 'wild_draw_four']

class Card:
    """Represents a single UNO card."""
    def __init__(self, card_id: str, color: str, card_type: str, value: Optional[str] = None):
        self.id = card_id
        self.color = color  # 'red', 'blue', 'green', 'yellow', 'wild'
        self.type = card_type  # 'number', 'skip', 'reverse', 'draw_two', 'wild', 'wild_draw_four'
        self.value = value  # '0'-'9' for number cards, or None/type string for action cards

    def get_score_value(self) -> int:
        """Returns official UNO points for scoring at round end."""
        if self.type == 'number' and self.value is not None:
            return int(self.value)
        elif self.type in SPECIAL_TYPES:
            return 20
        elif self.type in WILD_TYPES:
            return 50
        return 0

    def can_play_on(self, top_card: 'Card', active_color: str) -> bool:
        """Determines if this card can be legally played on top of the discard pile."""
        if self.color == 'wild':
            return True
        if self.color == active_color:
            return True
        if self.type == top_card.type and self.type != 'number':
            return True
        if self.type == 'number' and top_card.type == 'number' and self.value == top_card.value:
            return True
        return False

    def to_dict(self) -> Dict[str, Any]:
        """Serializes card object for JSON transmit via WebSockets."""
        return {
            'id': self.id,
            'color': self.color,
            'type': self.type,
            'value': self.value,
            'score': self.get_score_value()
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'Card':
        return cls(d['id'], d['color'], d['type'], d.get('value'))

    def __repr__(self):
        return f"Card({self.color}, {self.type}, {self.value})"


class Deck:
    """Represents the 108-card official UNO deck."""
    def __init__(self):
        self.draw_pile: List[Card] = []
        self.discard_pile: List[Card] = []
        self.reset_and_shuffle()

    def reset_and_shuffle(self):
        """Generates a standard 108-card UNO deck and shuffles it."""
        self.draw_pile = []
        self.discard_pile = []
        card_counter = 0

        for color in COLORS:
            # One '0' card per color
            card_counter += 1
            self.draw_pile.append(Card(f"{color}_0_{card_counter}", color, 'number', '0'))

            # Two of each '1'-'9' per color
            for val in range(1, 10):
                for _ in range(2):
                    card_counter += 1
                    self.draw_pile.append(Card(f"{color}_{val}_{card_counter}", color, 'number', str(val)))

            # Two of each action card per color
            for action in SPECIAL_TYPES:
                for _ in range(2):
                    card_counter += 1
                    self.draw_pile.append(Card(f"{color}_{action}_{card_counter}", color, action, action))

        # Four Wild cards
        for i in range(4):
            card_counter += 1
            self.draw_pile.append(Card(f"wild_wild_{card_counter}", 'wild', 'wild', 'wild'))

        # Four Wild Draw Four cards
        for i in range(4):
            card_counter += 1
            self.draw_pile.append(Card(f"wild_wd4_{card_counter}", 'wild', 'wild_draw_four', 'wild_draw_four'))

        random.shuffle(self.draw_pile)

    def draw(self, count: int = 1) -> List[Card]:
        """Draws specified number of cards, recycling discard pile if needed."""
        drawn = []
        for _ in range(count):
            if not self.draw_pile:
                self.recycle_discard_pile()
            if self.draw_pile:
                drawn.append(self.draw_pile.pop())
        return drawn

    def recycle_discard_pile(self):
        """Recycles discard pile (except top card) back into the draw pile."""
        if len(self.discard_pile) <= 1:
            return
        top = self.discard_pile.pop()
        cards_to_recycle = self.discard_pile
        self.discard_pile = [top]
        random.shuffle(cards_to_recycle)
        self.draw_pile.extend(cards_to_recycle)

    def push_discard(self, card: Card):
        """Pushes a card onto the discard pile."""
        self.discard_pile.append(card)

    def get_top_discard(self) -> Optional[Card]:
        """Returns the top card on the discard pile."""
        return self.discard_pile[-1] if self.discard_pile else None


class Player:
    """Represents a player in an UNO room."""
    def __init__(self, sid: str, name: str, is_host: bool = False, avatar_id: int = 1):
        self.sid = sid
        self.name = name
        self.is_host = is_host
        self.avatar_id = avatar_id
        self.hand: List[Card] = []
        self.called_uno: bool = False
        self.score: int = 0
        self.is_connected: bool = True

    def remove_card(self, card_id: str) -> Optional[Card]:
        """Removes and returns a card from player's hand by card ID."""
        for idx, card in enumerate(self.hand):
            if card.id == card_id:
                return self.hand.pop(idx)
        return None

    def has_card(self, card_id: str) -> bool:
        return any(c.id == card_id for c in self.hand)

    def calculate_hand_score(self) -> int:
        return sum(card.get_score_value() for card in self.hand)

    def to_dict(self, include_hand: bool = False) -> Dict[str, Any]:
        """Serializes player information."""
        d = {
            'sid': self.sid,
            'name': self.name,
            'is_host': self.is_host,
            'avatar_id': self.avatar_id,
            'card_count': len(self.hand),
            'called_uno': self.called_uno,
            'score': self.score,
            'is_connected': self.is_connected
        }
        if include_hand:
            d['hand'] = [card.to_dict() for card in self.hand]
        return d


class UnoGame:
    """Main UNO Game state controller for a single multiplayer room."""
    def __init__(self, room_code: str):
        self.room_code: str = room_code
        self.players: List[Player] = []
        self.deck: Deck = Deck()
        self.current_player_idx: int = 0
        self.direction: int = 1  # 1 for Clockwise, -1 for Counter-Clockwise
        self.active_color: str = 'red'
        self.status: str = 'lobby'  # 'lobby', 'playing', 'ended'
        self.winner: Optional[Player] = None
        self.last_action: str = "Game initialized."
        self.drawn_card_this_turn: bool = False
        self.pending_draw_count: int = 0  # Accumulator for stacked +2/+4 if enabled, or pending draw

    def add_player(self, sid: str, name: str, avatar_id: int = 1) -> Player:
        """Adds a player to the game lobby."""
        is_host = (len(self.players) == 0)
        player = Player(sid=sid, name=name, is_host=is_host, avatar_id=avatar_id)
        self.players.append(player)
        return player

    def remove_player(self, sid: str) -> Optional[Player]:
        """Removes a player from the game."""
        player = self.get_player(sid)
        if player:
            idx = self.players.index(player)
            self.players.remove(player)
            if self.players and player.is_host:
                self.players[0].is_host = True  # Promote next player to host
            if self.status == 'playing':
                if idx <= self.current_player_idx and self.current_player_idx > 0:
                    self.current_player_idx = (self.current_player_idx - 1) % len(self.players)
                if len(self.players) < 2:
                    self.status = 'ended'
                    self.last_action = "Game ended due to insufficient players."
        return player

    def get_player(self, sid: str) -> Optional[Player]:
        for p in self.players:
            if p.sid == sid:
                return p
        return None

    def get_current_player(self) -> Optional[Player]:
        if not self.players:
            return None
        return self.players[self.current_player_idx % len(self.players)]

    def start_game(self) -> bool:
        """Starts the UNO game round."""
        if len(self.players) < 2 or len(self.players) > 10:
            return False

        self.deck.reset_and_shuffle()
        self.status = 'playing'
        self.direction = 1
        self.current_player_idx = 0
        self.winner = None
        self.last_action = "Game started! Dealing cards..."

        # Deal 7 cards to each player
        for p in self.players:
            p.hand = self.deck.draw(7)
            p.called_uno = False

        # Flip starting top discard card (must not be Wild Draw Four)
        top_card = self.deck.draw(1)[0]
        while top_card.type == 'wild_draw_four':
            self.deck.draw_pile.insert(0, top_card)
            top_card = self.deck.draw(1)[0]

        self.deck.push_discard(top_card)

        # Set active color
        if top_card.color == 'wild':
            self.active_color = random.choice(COLORS)
        else:
            self.active_color = top_card.color

        # Handle initial action card effect if top_card is special
        self._apply_initial_top_card_effect(top_card)
        return True

    def _apply_initial_top_card_effect(self, top_card: Card):
        """Applies initial top card action if first card is Skip, Reverse, or Draw Two."""
        curr = self.get_current_player()
        if top_card.type == 'skip':
            self.last_action = f"First card is Skip! {curr.name}'s turn is skipped."
            self.advance_turn(steps=1)
        elif top_card.type == 'reverse':
            if len(self.players) == 2:
                self.last_action = f"First card is Reverse! {curr.name}'s turn is skipped in 2-player mode."
                self.advance_turn(steps=1)
            else:
                self.direction *= -1
                self.last_action = "First card is Reverse! Play direction reversed."
        elif top_card.type == 'draw_two':
            self.last_action = f"First card is Draw Two! {curr.name} draws 2 cards and turn is skipped."
            curr.hand.extend(self.deck.draw(2))
            self.advance_turn(steps=1)

    def advance_turn(self, steps: int = 1):
        """Advances current player index taking into account direction."""
        num_p = len(self.players)
        if num_p == 0:
            return
        self.current_player_idx = (self.current_player_idx + (steps * self.direction)) % num_p
        self.drawn_card_this_turn = False

    def play_card(self, sid: str, card_id: str, chosen_color: Optional[str] = None) -> Tuple[bool, str]:
        """Executes card play action for the given player SID."""
        curr_player = self.get_current_player()
        if not curr_player or curr_player.sid != sid:
            return False, "Not your turn!"

        card = curr_player.remove_card(card_id)
        if not card:
            return False, "Card not found in hand."

        top_card = self.deck.get_top_discard()
        if not card.can_play_on(top_card, self.active_color):
            # Return card to hand if illegal
            curr_player.hand.append(card)
            return False, "Illegal card move!"

        # Push card to discard pile
        self.deck.push_discard(card)

        # Reset UNO call status if player has more than 1 card
        if len(curr_player.hand) != 1:
            curr_player.called_uno = False

        # Update active color
        if card.color == 'wild':
            if chosen_color in COLORS:
                self.active_color = chosen_color
            else:
                self.active_color = random.choice(COLORS)
        else:
            self.active_color = card.color

        self.last_action = f"{curr_player.name} played {card.color.upper()} {card.value or card.type}."

        # Check Win condition
        if len(curr_player.hand) == 0:
            self.status = 'ended'
            self.winner = curr_player
            # Calculate final round score
            round_score = sum(p.calculate_hand_score() for p in self.players if p.sid != curr_player.sid)
            curr_player.score += round_score
            self.last_action = f"🎉 {curr_player.name} won the round and scored {round_score} points!"
            return True, "Win"

        # Apply Special Card Actions
        if card.type == 'skip':
            self.advance_turn(steps=2)
            self.last_action += " Next player skipped!"
        elif card.type == 'reverse':
            if len(self.players) == 2:
                self.advance_turn(steps=2)
                self.last_action += " 2-Player Reverse! Opponent skipped."
            else:
                self.direction *= -1
                self.advance_turn(steps=1)
                self.last_action += " Direction reversed!"
        elif card.type == 'draw_two':
            # Next player draws 2 cards and turn is skipped
            next_idx = (self.current_player_idx + self.direction) % len(self.players)
            victim = self.players[next_idx]
            drawn = self.deck.draw(2)
            victim.hand.extend(drawn)
            self.last_action += f" {victim.name} draws 2 cards and turn is skipped!"
            self.advance_turn(steps=2)
        elif card.type == 'wild_draw_four':
            next_idx = (self.current_player_idx + self.direction) % len(self.players)
            victim = self.players[next_idx]
            drawn = self.deck.draw(4)
            victim.hand.extend(drawn)
            self.last_action += f" Color set to {self.active_color.upper()}! {victim.name} draws 4 cards and turn skipped!"
            self.advance_turn(steps=2)
        else:
            # Standard card
            self.advance_turn(steps=1)

        return True, "Card played successfully."

    def player_draw_card(self, sid: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Allows active player to draw 1 card from deck."""
        curr_player = self.get_current_player()
        if not curr_player or curr_player.sid != sid:
            return False, "Not your turn!", None

        if self.drawn_card_this_turn:
            return False, "You already drew a card this turn!", None

        drawn_cards = self.deck.draw(1)
        if not drawn_cards:
            return False, "Deck empty!", None

        drawn_card = drawn_cards[0]
        curr_player.hand.append(drawn_card)
        self.drawn_card_this_turn = True
        self.last_action = f"{curr_player.name} drew a card."

        top_card = self.deck.get_top_discard()
        is_playable = drawn_card.can_play_on(top_card, self.active_color)

        return True, f"Drew {drawn_card.color} {drawn_card.value or drawn_card.type}", {
            'card': drawn_card.to_dict(),
            'is_playable': is_playable
        }

    def pass_turn(self, sid: str) -> Tuple[bool, str]:
        """Passes turn after drawing a card."""
        curr_player = self.get_current_player()
        if not curr_player or curr_player.sid != sid:
            return False, "Not your turn!"

        if not self.drawn_card_this_turn:
            return False, "You must draw a card before passing!"

        self.last_action = f"{curr_player.name} passed turn."
        self.advance_turn(steps=1)
        return True, "Turn passed."

    def call_uno(self, sid: str) -> Tuple[bool, str]:
        """Registers an UNO call for a player with 1 card left."""
        player = self.get_player(sid)
        if not player:
            return False, "Player not found."

        if len(player.hand) == 1:
            player.called_uno = True
            self.last_action = f"🔥 {player.name} CALLED UNO!"
            return True, f"{player.name} called UNO!"
        return False, "You can only call UNO when you have exactly 1 card!"

    def catch_uno(self, catcher_sid: str, target_sid: str) -> Tuple[bool, str]:
        """Allows any player to catch an opponent who has 1 card and forgot to call UNO."""
        catcher = self.get_player(catcher_sid)
        target = self.get_player(target_sid)

        if not target or not catcher:
            return False, "Player not found."

        if len(target.hand) == 1 and not target.called_uno:
            # Penalty: Target player draws 2 cards
            penalty_cards = self.deck.draw(2)
            target.hand.extend(penalty_cards)
            self.last_action = f"🚨 {catcher.name} CAUGHT {target.name} NOT CALLING UNO! {target.name} draws 2 cards penalty!"
            return True, f"{target.name} caught! +2 cards penalty applied."

        return False, "Target is safe (has called UNO or does not have 1 card)."

    def rematch(self) -> bool:
        """Resets round for rematch while keeping score and players."""
        if len(self.players) < 2:
            return False
        return self.start_game()

    def get_state_for_player(self, player_sid: str) -> Dict[str, Any]:
        """Builds full JSON state representation tailored for a specific player."""
        top_card = self.deck.get_top_discard()
        curr_player = self.get_current_player()

        return {
            'room_code': self.room_code,
            'status': self.status,
            'active_color': self.active_color,
            'direction': self.direction,
            'top_discard': top_card.to_dict() if top_card else None,
            'deck_count': len(self.deck.draw_pile),
            'current_turn_sid': curr_player.sid if curr_player else None,
            'current_turn_name': curr_player.name if curr_player else None,
            'drawn_this_turn': self.drawn_card_this_turn if curr_player and curr_player.sid == player_sid else False,
            'last_action': self.last_action,
            'winner': self.winner.to_dict() if self.winner else None,
            'players': [p.to_dict(include_hand=(p.sid == player_sid)) for p in self.players]
        }
