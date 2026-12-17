"""Réseau de neurones : 1 couche cachée (6 neurones tanh), sortie linéaire."""
import warnings

import numpy as np
from sklearn.compose import TransformedTargetRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


class MLPModel:
    def __init__(self, hidden: int = 6, epochs: int = 100, lr: float = 0.05, seed: int = 42):
        net = MLPRegressor(
            hidden_layer_sizes=(hidden,),
            activation="tanh",
            solver="sgd",
            batch_size=1,
            learning_rate="constant",
            learning_rate_init=lr,
            momentum=0.0,               
            alpha=0.0,        
            max_iter=epochs,
            n_iter_no_change=epochs, 
            tol=0.0,
            shuffle=True,
            random_state=seed,
        )

        self.model = TransformedTargetRegressor(
            regressor=make_pipeline(StandardScaler(), net),
            transformer=StandardScaler(),
        )

    def train(self, X, y):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            self.model.fit(np.asarray(X, dtype=float), np.asarray(y, dtype=float))
        return self

    def predict(self, x) -> float:
        pred = self.model.predict(np.asarray(x, dtype=float).reshape(1, -1))
        return max(0.0, float(np.ravel(pred)[0]))
