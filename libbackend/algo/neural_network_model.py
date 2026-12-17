import warnings
import numpy as np
from sklearn.compose import TransformedTargetRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


class MLPModel:
    """MLP matching the PHP: 1 hidden layer (6 tanh units), linear output,
    SGD one sample at a time, 100 epochs, X and price standardized."""

    def __init__(self, hidden: int = 6, epochs: int = 100, lr: float = 0.05, seed: int = 42):
        net = MLPRegressor(
            hidden_layer_sizes=(hidden,),
            activation="tanh", # hidden layer
            batch_size=1, # update after every sample
            learning_rate="constant",
            learning_rate_init=lr,
            alpha=0.0,
            max_iter=epochs, # epoques
            n_iter_no_change=epochs, # don't stop early
            shuffle=True,
            random_state=seed,
        )
        self.model = TransformedTargetRegressor(
            regressor=make_pipeline(StandardScaler(), net),
            transformer=StandardScaler(),
        )

    def train(self, X, y):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float).reshape(-1, 1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            self.model.fit(X, y)
        return self

    def predict(self, x) -> float:
        pred = self.model.predict(np.asarray(x, dtype=float).reshape(1, -1))
        return max(0.0, float(np.ravel(pred)[0]))