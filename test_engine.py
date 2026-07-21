"""
Unit tests for uno_engine.py to verify UNO game mechanics.
"""

import unittest
from uno_engine import Card, Deck, Player, UnoGame, COLORS

class TestUnoEngine(unittest.TestCase):
    def test_deck_composition(self):
        deck = Deck()
        self.assertEqual(len(deck.draw_pile), 108)

        # Count cards by color/type
        wilds = [c for c in deck.draw_pile if c.color == 'wild' and c.type == 'wild']
        wd4s = [c for c in deck.draw_pile if c.color == 'wild' and c.type == 'wild_draw_four']
        self.assertEqual(len(wilds), 4)
        self.assertEqual(len(wd4s), 4)

        for color in COLORS:
            zeros = [c for c in deck.draw_pile if c.color == color and c.value == '0']
            self.assertEqual(len(zeros), 1)
            fives = [c for c in deck.draw_pile if c.color == color and c.value == '5']
            self.assertEqual(len(fives), 2)
            skips = [c for c in deck.draw_pile if c.color == color and c.type == 'skip']
            self.assertEqual(len(skips), 2)

    def test_game_flow(self):
        game = UnoGame("TEST")
        p1 = game.add_player("sid1", "Alice", 1)
        p2 = game.add_player("sid2", "Bob", 2)
        p3 = game.add_player("sid3", "Charlie", 3)

        self.assertTrue(game.start_game())
        self.assertEqual(len(p1.hand), 7)
        self.assertEqual(len(p2.hand), 7)
        self.assertEqual(len(p3.hand), 7)
        self.assertEqual(game.status, 'playing')

        # Test turn mechanics
        curr = game.get_current_player()
        self.assertEqual(curr.sid, "sid1")

        # Test UNO call penalty catch
        target_p = p2
        target_p.hand = [Card("c1", "red", "number", "1")]
        target_p.called_uno = False

        success, msg = game.catch_uno("sid1", "sid2")
        self.assertTrue(success)
        self.assertEqual(len(target_p.hand), 3)  # Drawn 2 penalty cards

    def test_card_matching(self):
        top_red_5 = Card("c1", "red", "number", "5")
        red_9 = Card("c2", "red", "number", "9")
        blue_5 = Card("c3", "blue", "number", "5")
        green_7 = Card("c4", "green", "number", "7")
        wild_card = Card("c5", "wild", "wild", "wild")

        self.assertTrue(red_9.can_play_on(top_red_5, "red"))
        self.assertTrue(blue_5.can_play_on(top_red_5, "red"))
        self.assertFalse(green_7.can_play_on(top_red_5, "red"))
        self.assertTrue(wild_card.can_play_on(top_red_5, "red"))

if __name__ == '__main__':
    unittest.main()
