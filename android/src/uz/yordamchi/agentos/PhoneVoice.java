package uz.yordamchi.agentos;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.speech.RecognizerIntent;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.webkit.WebView;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.Locale;

final class PhoneVoice {
    static final int DICTATION = 32;
    private final Activity activity;
    private final WebView view;
    private final TextToSpeech speech;
    private boolean ready;

    PhoneVoice(Activity activity, WebView view) {
        this.activity = activity;
        this.view = view;
        speech = new TextToSpeech(activity, state -> ready = state == TextToSpeech.SUCCESS);
        speech.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            public void onStart(String id) { event("start",""); }
            public void onDone(String id) { event("end",""); }
            public void onError(String id) { event("error","Ovozni ijro etib bo‘lmadi."); }
            public void onStop(String id, boolean interrupted) { event("end",""); }
            public void onRangeStart(String id, int start, int end, int frame) { event("word",Integer.toString(end-start)); }
        });
    }

    private void event(String name, String value) {
        String js = "window.onPhoneVoice && onPhoneVoice("+JSONObject.quote(name)+","+JSONObject.quote(value)+")";
        activity.runOnUiThread(() -> {if (!activity.isDestroyed()) view.evaluateJavascript(js,null);});
    }

    void dictate() {
        speech.stop();
        Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE,"uz-UZ");
        try {
            activity.startActivityForResult(intent,DICTATION);
        } catch (ActivityNotFoundException unavailable) {
            event("error","Telefonda ovozni matnga aylantiruvchi xizmat topilmadi.");
        }
    }

    void transcription(Intent result) {
        ArrayList<String> values = result.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
        if (values!=null && !values.isEmpty()) event("text",values.get(0));
    }

    void read(String text) {
        if (speech.isSpeaking()) { speech.stop(); return; }
        if (!ready) { event("error","Telefondagi ovoz xizmatini tekshiring."); return; }
        if (text.isEmpty()) return;
        Locale uz = Locale.forLanguageTag("uz-UZ");
        speech.setLanguage(speech.isLanguageAvailable(uz)>=0 ? uz : Locale.getDefault());
        int limit = TextToSpeech.getMaxSpeechInputLength();
        // Split at word boundaries so a long answer is read in full.
        for (int from=0; from<text.length();) {
            int end=Math.min(text.length(),from+limit);
            if (end<text.length()) {
                int space=text.lastIndexOf(' ',end-1);
                if (space>from) end=space+1;
                else if (Character.isHighSurrogate(text.charAt(end-1))) end--;
            }
            int result = speech.speak(text.substring(from,end),from==0?TextToSpeech.QUEUE_FLUSH:TextToSpeech.QUEUE_ADD,null,"answer-"+from);
            if (result==TextToSpeech.ERROR) {event("error","Ovozni ijro etib bo‘lmadi.");break;}
            from=end;
        }
    }
    void close() {speech.stop();speech.shutdown();}
}
