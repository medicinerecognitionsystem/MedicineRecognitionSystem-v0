package np.edu.mrs.medrec.ui;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import androidx.core.content.ContextCompat;
import androidx.lifecycle.LiveData;
import androidx.lifecycle.MutableLiveData;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Executor;

/** Reads sentences aloud with the phone's own text-to-speech. Main thread only. */
final class Speaker {
    enum State { SILENT, SPEAKING, UNAVAILABLE }

    private final MutableLiveData<State> state = new MutableLiveData<>(State.SILENT);
    private final Executor mainThread;
    private final AudioManager audio;
    private final AudioFocusRequest focus;
    private final TextToSpeech engine;
    private boolean isReady;

    /** What is being read, or waits for the engine to start. */
    private List<String> sentences = List.of();
    /** Tells the current reading from one that was stopped. */
    private int reading;

    Speaker(Context context) {
        mainThread = ContextCompat.getMainExecutor(context);
        audio = context.getSystemService(AudioManager.class);
        AudioAttributes speech = new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                .build();
        // Music gets quieter while we talk, and a phone call ends the talking.
        focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
                .setAudioAttributes(speech)
                .setOnAudioFocusChangeListener(change -> {
                    if (change == AudioManager.AUDIOFOCUS_LOSS
                            || change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) {
                        stop();
                    }
                })
                .build();
        // Posted, because a missing engine is reported before the constructor returns.
        engine = new TextToSpeech(context, status -> mainThread.execute(() -> onStarted(status)));
        engine.setAudioAttributes(speech);
        engine.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            @Override
            public void onStart(String id) {}

            @Override
            public void onDone(String id) {
                mainThread.execute(() -> onFinished(id));
            }

            @Override
            public void onError(String id) {
                mainThread.execute(() -> onFinished(id));
            }
        });
    }

    LiveData<State> state() {
        return state;
    }

    void speak(List<String> sentences) {
        if (state.getValue() == State.UNAVAILABLE) return;
        this.sentences = sentences;
        reading++;
        state.setValue(State.SPEAKING);
        if (isReady) read();
    }

    void stop() {
        if (state.getValue() != State.SPEAKING) return;
        reading++;
        engine.stop();
        silence();
    }

    void close() {
        stop();
        engine.shutdown();
    }

    private void onStarted(int status) {
        // The labels are in English, whatever the phone is set to.
        Locale phone = Locale.getDefault();
        Locale english = phone.getLanguage().equals("en") ? phone : Locale.US;
        if (status != TextToSpeech.SUCCESS
                || engine.setLanguage(english) < TextToSpeech.LANG_AVAILABLE) {
            state.setValue(State.UNAVAILABLE);
            return;
        }
        isReady = true;
        if (state.getValue() == State.SPEAKING) read();
    }

    private void read() {
        audio.requestAudioFocus(focus);
        for (int i = 0; i < sentences.size(); i++) {
            engine.speak(
                    sentences.get(i),
                    i == 0 ? TextToSpeech.QUEUE_FLUSH : TextToSpeech.QUEUE_ADD,
                    null,
                    id(i));
        }
    }

    private String id(int sentence) {
        return reading + ":" + sentence;
    }

    private void onFinished(String id) {
        if (id.equals(id(sentences.size() - 1))) silence();
    }

    private void silence() {
        audio.abandonAudioFocusRequest(focus);
        state.setValue(State.SILENT);
    }
}
