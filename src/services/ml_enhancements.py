import tensorflow as tf
from tensorflow.keras import layers, models

class OptionsPricePredictor:
    """LSTM model for predicting option price dynamics.
    
    The model expects input shape (time_steps, feature_dim) where
    * ``time_steps`` – e.g., 60 days of historical data
    * ``feature_dim`` – e.g., 10 engineered features (price, greeks, iv, etc.)
    """
    def build_lstm_model(self) -> tf.keras.Model:
        model = models.Sequential([
            layers.LSTM(64, return_sequences=True, input_shape=(60, 10)),
            layers.Dropout(0.2),
            layers.LSTM(32),
            layers.Dense(16, activation='relu'),
            layers.Dense(1)
        ])
        model.compile(optimizer='adam', loss='mse')
        return model

    def train(self, X, y, epochs=20, batch_size=32, validation_split=0.2):
        """Train the LSTM model on supplied data.
        
        * ``X`` – ndarray of shape (samples, 60, 10)
        * ``y`` – target price series (samples,)
        """
        model = self.build_lstm_model()
        model.fit(X, y, epochs=epochs, batch_size=batch_size, validation_split=validation_split)
        self.model = model
        return model

    def predict(self, X):
        """Run inference on new data using the trained model."""
        if not hasattr(self, 'model'):
            raise RuntimeError('Model has not been trained yet.')
        return self.model.predict(X)
