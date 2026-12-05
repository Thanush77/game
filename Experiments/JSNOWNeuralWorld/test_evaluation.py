import unittest
import numpy as np
try:
    from trial import branch_scores
except ImportError:
    branch_scores = None


class EvaluationTests(unittest.TestCase):
    def test_changed_images_do_not_pass_directional_test(self):
        self.assertIsNotNone(branch_scores, 'paired evaluation is not implemented')
        left = np.zeros((10, 2, 2, 3), np.uint8)
        right = np.full_like(left, 255)
        good = branch_scores(left, right, left, right)
        self.assertTrue(good['bothDirectionsCorrect'])
        wrong = branch_scores(left, right, right, left)
        self.assertFalse(wrong['bothDirectionsCorrect'])
        same = branch_scores(left, right, np.full_like(left, 100), np.full_like(left, 100))
        self.assertFalse(same['bothDirectionsCorrect'])


if __name__ == '__main__': unittest.main()
