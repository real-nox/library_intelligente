import math
import numpy as np
from sklearn.ensemble import RandomForestRegressor

class ForestModel:
    """Random forest matching the PHP: 40 trees, depth <= 6, bagging, random feature subset per split."""

    def __init__(self, trees: int = 40, max_depth: int = 6, seed: int = 42):
        self.trees = trees
        self.max_depth = max_depth
        self.seed = seed
        self.model: RandomForestRegressor

    def train(self, X, y):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)

        max_features = min(X.shape[1], max(2, math.ceil(X.shape[1] / 3)))

        self.model = RandomForestRegressor(
            n_estimators=self.trees,
            max_depth=self.max_depth,
            min_samples_split=4,
            max_features=max_features,
            bootstrap=True,
            random_state=self.seed,
            n_jobs=-1,
        )
        self.model.fit(X, y)
        return self

    def predict(self, x) -> float:
        pred = self.model.predict(np.asarray(x, dtype=float).reshape(1, -1))[0]
        return float(pred)

    def importances(self, feature_names=None):
        """Which features drive the price (new, not in the PHP)."""
        names = feature_names or [f"x{i}" for i in range(len(self.model.feature_importances_))]
        return sorted(zip(names, self.model.feature_importances_), key=lambda t: -t[1])