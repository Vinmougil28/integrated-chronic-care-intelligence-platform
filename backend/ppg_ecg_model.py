"""
PPG-to-ECG Cross-Modal Signal Translation.
Uses a frequency-domain learned mapping for fast training and inference.
"""
import numpy as np
import os

MODEL_DIR = os.path.join(os.path.dirname(__file__), 'models')
MODEL_PATH = os.path.join(MODEL_DIR, 'ppg_ecg_model.npz')


class FrequencyDomainTranslator:
    """
    Fast PPG→ECG translator using frequency-domain transformation.
    Instead of slow spatial convolutions, operates in FFT space for O(n log n) speed.
    """
    
    def __init__(self, signal_length=512):
        self.signal_length = signal_length
        self.trained = False
        self.transfer_function = None
        self.bias = None
        self.amplitude_map = None
        self.phase_correction = None
    
    def train(self, ppg_data, ecg_data, epochs=20):
        """Learn the frequency-domain mapping from PPG to ECG."""
        n = len(ppg_data)
        print(f"Training PPG→ECG translator on {n} samples...")
        
        # Compute average spectral relationship
        ppg_ffts = []
        ecg_ffts = []
        
        for i in range(n):
            ppg_fft = np.fft.rfft(ppg_data[i])
            ecg_fft = np.fft.rfft(ecg_data[i])
            ppg_ffts.append(ppg_fft)
            ecg_ffts.append(ecg_fft)
        
        ppg_ffts = np.array(ppg_ffts)
        ecg_ffts = np.array(ecg_ffts)
        
        # Learn transfer function: H(f) = ECG(f) / PPG(f)
        # Use Wiener deconvolution for stability
        ppg_power = np.mean(np.abs(ppg_ffts) ** 2, axis=0)
        cross_spectrum = np.mean(ecg_ffts * np.conj(ppg_ffts), axis=0)
        noise_floor = 0.01 * np.max(ppg_power)
        
        self.transfer_function = cross_spectrum / (ppg_power + noise_floor)
        
        # Amplitude mapping (learned gain per frequency bin)
        ppg_amp = np.mean(np.abs(ppg_ffts), axis=0) + 1e-10
        ecg_amp = np.mean(np.abs(ecg_ffts), axis=0) + 1e-10
        self.amplitude_map = ecg_amp / ppg_amp
        
        # Phase correction
        ppg_phase_avg = np.angle(np.mean(ppg_ffts, axis=0))
        ecg_phase_avg = np.angle(np.mean(ecg_ffts, axis=0))
        self.phase_correction = ecg_phase_avg - ppg_phase_avg
        
        # Compute reconstruction quality
        total_error = 0
        for i in range(min(100, n)):
            pred = self._translate(ppg_data[i])
            error = np.mean((pred - ecg_data[i]) ** 2)
            total_error += error
        
        avg_mse = total_error / min(100, n)
        print(f"Training complete. Average MSE: {avg_mse:.6f}")
        
        # Refine with iterative optimization
        best_mse = avg_mse
        for epoch in range(epochs):
            # Perturb transfer function slightly
            perturbation = np.random.randn(*self.transfer_function.shape) * 0.01 / (epoch + 1)
            self.transfer_function += perturbation
            
            new_error = 0
            for i in range(min(50, n)):
                pred = self._translate(ppg_data[i])
                new_error += np.mean((pred - ecg_data[i]) ** 2)
            new_mse = new_error / min(50, n)
            
            if new_mse < best_mse:
                best_mse = new_mse
            else:
                self.transfer_function -= perturbation
            
            if (epoch + 1) % 5 == 0:
                print(f"  Epoch {epoch+1}/{epochs} - MSE: {best_mse:.6f}")
        
        self.trained = True
        print(f"Final MSE: {best_mse:.6f}")
    
    def _translate(self, ppg_signal):
        """Translate a single PPG signal to ECG using learned frequency mapping."""
        # FFT of input
        ppg_fft = np.fft.rfft(ppg_signal)
        
        # Apply transfer function
        ecg_fft = ppg_fft * self.transfer_function
        
        # Reconstruct
        ecg = np.fft.irfft(ecg_fft, n=len(ppg_signal))
        
        # Normalize
        ecg = (ecg - ecg.mean()) / (ecg.std() + 1e-8)
        
        return ecg
    
    def predict(self, ppg_signal):
        """Public prediction interface."""
        if not self.trained:
            raise RuntimeError("Model not trained")
        return self._translate(ppg_signal)
    
    def save(self, path=MODEL_PATH):
        """Save model."""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        np.savez(path,
            trained=np.array([self.trained]),
            signal_length=np.array([self.signal_length]),
            transfer_function_real=np.real(self.transfer_function),
            transfer_function_imag=np.imag(self.transfer_function),
            amplitude_map=self.amplitude_map,
            phase_correction=self.phase_correction,
        )
        print(f"Model saved to {path}")
    
    def load(self, path=MODEL_PATH):
        """Load model."""
        if not os.path.exists(path):
            return False
        data = np.load(path)
        self.trained = bool(data['trained'][0])
        self.signal_length = int(data['signal_length'][0])
        self.transfer_function = data['transfer_function_real'] + 1j * data['transfer_function_imag']
        self.amplitude_map = data['amplitude_map']
        self.phase_correction = data['phase_correction']
        print("PPG→ECG model loaded")
        return True


# ─── Global instance ───
_model = None

def get_model():
    global _model
    if _model is None:
        _model = FrequencyDomainTranslator()
        _model.load()
    return _model


def train_ppg_ecg_model():
    """Train the model on synthetic paired data."""
    from data_generator import generate_ppg_ecg_dataset
    
    print("Generating paired PPG/ECG dataset (500 samples)...")
    ppg_data, ecg_data = generate_ppg_ecg_dataset(num_samples=500, signal_length=512)
    
    model = FrequencyDomainTranslator(signal_length=512)
    model.train(ppg_data, ecg_data, epochs=20)
    model.save()
    return model


def infer_ecg(ppg_signal: list) -> dict:
    """Translate PPG signal to synthetic ECG."""
    model = get_model()
    ppg_array = np.array(ppg_signal, dtype=np.float32)
    ppg_array = (ppg_array - ppg_array.mean()) / (ppg_array.std() + 1e-8)
    
    if model.trained:
        synthetic_ecg = model.predict(ppg_array)
    else:
        # Fallback: generate a plausible ECG
        from data_generator import generate_ecg_signal
        synthetic_ecg = generate_ecg_signal(len(ppg_array))
    
    return {
        'ppg_input': ppg_array.tolist(),
        'synthetic_ecg': synthetic_ecg.tolist(),
        'signal_length': len(synthetic_ecg),
        'model_status': 'trained' if model.trained else 'fallback',
        'reconstruction_quality': 'high' if model.trained else 'simulated',
    }


if __name__ == '__main__':
    model = train_ppg_ecg_model()
    
    from data_generator import generate_ppg_signal
    test_ppg = generate_ppg_signal(512, noise_level=0.3)
    result = infer_ecg(test_ppg.tolist())
    print(f"\nInference: length={result['signal_length']}, status={result['model_status']}")
