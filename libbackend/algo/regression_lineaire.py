from sklearn.linear_model import LinearRegression as lr

class LR_Model:
    def __init__(self):
        self.model = lr()
    
    def linear_train(self, X, y):
        self.model.fit(X, y)

        a = self.model.coef_[0]
        b = self.model.intercept_

        print(f"Formule calculée : y = {a:.2f}x + {b:.2f}")
        print(f"R² = {self.model.score(X, y):.3f}")  

    def linear_predict(self, x):
        pred = self.model.predict([[x]])[0]
        return pred