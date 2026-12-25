import numpy as np
from sklearn.linear_model import Ridge

class LR_Model:
    
    def __init__(self, alpha: float = 0.1):
        self.model = Ridge(alpha=alpha, fit_intercept=True)

    def train(self, X, y):
        self.model.fit(np.asarray(X, dtype=float), np.asarray(y, dtype=float))
        return self

    def predict(self, x) -> float:
        pred = self.model.predict(np.asarray(x, dtype=float).reshape(1, -1))[0]
        return max(0.0, float(pred))