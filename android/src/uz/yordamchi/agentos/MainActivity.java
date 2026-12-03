package uz.yordamchi.agentos;

import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.webkit.*;
import android.util.Base64;
import android.security.keystore.*;
import org.json.JSONObject;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import javax.net.ssl.*;
import java.io.*;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.cert.X509Certificate;
import java.security.cert.CertificateException;
import java.util.concurrent.*;

public final class MainActivity extends Activity {
    private WebView view;
    private PhoneVoice voice;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private static final String ALIAS = "agentos-link";

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xff091025);
        getWindow().setNavigationBarColor(0xff091025);
        view = new WebView(this);
        view.setBackgroundColor(0xff091025);
        view.getSettings().setJavaScriptEnabled(true);
        view.getSettings().setAllowContentAccess(false);
        view.getSettings().setAllowFileAccess(false);
        view.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) { return true; }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest req) {
                if (req.getUrl().toString().startsWith("file:///android_asset/")) return null;
                return new WebResourceResponse("text/plain","UTF-8",new ByteArrayInputStream(new byte[0]));
            }
        });
        voice = new PhoneVoice(this,view);
        view.addJavascriptInterface(new Bridge(),"AgentOS");
        setContentView(view);
        view.loadUrl("file:///android_asset/home.html");
    }

    private SecretKey key() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (!store.containsAlias(ALIAS)) {
            KeyGenerator gen = KeyGenerator.getInstance("AES","AndroidKeyStore");
            gen.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
            gen.generateKey();
        }
        return (SecretKey)store.getKey(ALIAS,null);
    }

    private void save(String data) throws Exception {
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE,key());
        getPreferences(0).edit().putString("iv",Base64.encodeToString(cipher.getIV(),Base64.NO_WRAP))
            .putString("link",Base64.encodeToString(cipher.doFinal(data.getBytes(StandardCharsets.UTF_8)),Base64.NO_WRAP)).apply();
    }
    private JSONObject read() throws Exception {
        Cipher cipher=Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Base64.decode(getPreferences(0).getString("iv",""),0)));
        return new JSONObject(new String(cipher.doFinal(Base64.decode(getPreferences(0).getString("link",""),0)),StandardCharsets.UTF_8));
    }

    private JSONObject call(JSONObject link,String action,String payload) throws Exception {
        String host=link.getString("host"), pin=link.getString("pin");
        if (!host.matches("[0-9]{1,3}(\\.[0-9]{1,3}){3}") || !pin.matches("[0-9a-f]{64}"))
            throw new IOException("Juftlash kodi noto‘g‘ri.");
        SSLContext tls=SSLContext.getInstance("TLS");
        tls.init(null,new TrustManager[]{new X509TrustManager() {
            public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
            public void checkClientTrusted(X509Certificate[] chain,String auth) throws CertificateException { throw new CertificateException(); }
            public void checkServerTrusted(X509Certificate[] chain,String auth) throws CertificateException {
                if(chain.length==0) throw new CertificateException();
                chain[0].checkValidity();
                try {
                    byte[] hash=MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded());
                    StringBuilder value=new StringBuilder();
                    for(byte b:hash)value.append(String.format(java.util.Locale.ROOT,"%02x",b&255));
                    if(!value.toString().equals(pin))throw new CertificateException("Sertifikat mos kelmadi.");
                } catch(NoSuchAlgorithmException e){throw new CertificateException(e);}
            }
        }},null);
        HttpsURLConnection conn=(HttpsURLConnection)new URL("https",host,link.getInt("port"),"/phone/"+action).openConnection();
        try {
            conn.setSSLSocketFactory(tls.getSocketFactory());
            conn.setHostnameVerifier((h,s)->host.equals(h)); // The exact certificate is pinned above.
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(8000);conn.setReadTimeout(360000);
            conn.setRequestMethod("POST");conn.setDoOutput(true);
            conn.setRequestProperty("Authorization","Bearer "+link.getString("token"));
            conn.setRequestProperty("Content-Type","application/json");
            try(OutputStream out=conn.getOutputStream()){out.write(payload.getBytes(StandardCharsets.UTF_8));}
            int status=conn.getResponseCode();
            if(status==401)throw new IOException("Ulanish bekor qilingan. Qayta juftlang.");
            InputStream in=status>=400?conn.getErrorStream():conn.getInputStream();
            if(in==null)throw new IOException("Server javob bermadi.");
            try(BufferedReader reader=new BufferedReader(new InputStreamReader(in,StandardCharsets.UTF_8))){
                StringBuilder text=new StringBuilder();String line;
                while((line=reader.readLine())!=null && text.length()<180000)text.append(line);
                return new JSONObject(text.toString());
            }
        } finally {conn.disconnect();}
    }

    public final class Bridge {
        @JavascriptInterface public void dictate(){runOnUiThread(()->voice.dictate());}
        @JavascriptInterface public void readAloud(String text){runOnUiThread(()->voice.read(text));}
        @JavascriptInterface public boolean paired(){return getPreferences(0).contains("link");}
        @JavascriptInterface public void submit(String action,String data){
            worker.execute(()->{
                JSONObject result;
                try {
                    if(action.equals("unlink")){getPreferences(0).edit().clear().apply();result=new JSONObject();}
                    else if(action.equals("pair")){
                        String value=new String(Base64.decode(data.trim(),Base64.URL_SAFE),StandardCharsets.UTF_8);
                        result=call(new JSONObject(value),"status","{}"); save(value);
                    } else if(action.equals("chat")||action.equals("search")||action.equals("status")||action.equals("news")){
                        result=call(read(),action,data);
                    } else return;
                } catch(Exception ex){
                    result=new JSONObject();
                    String message="Ulanishni tekshiring. Telefon va kompyuter bir Wi-Fi tarmog‘ida, AgentOS esa ochiq bo‘lishi kerak.";
                    if("Ulanish bekor qilingan. Qayta juftlang.".equals(ex.getMessage())) {
                        message=ex.getMessage();
                        getPreferences(0).edit().clear().apply();
                    } else if(action.equals("pair") && (ex instanceof org.json.JSONException || ex instanceof IllegalArgumentException)) {
                        message="Juftlash kodini to‘liq nusxalab kiriting.";
                    }
                    try {result.put("error",message);}catch(org.json.JSONException ignored){}
                }
                String js="receive("+JSONObject.quote(action)+","+JSONObject.quote(result.toString())+")";
                runOnUiThread(()->{if(!isDestroyed())view.evaluateJavascript(js,null);});
            });
        }
    }
    @Override protected void onActivityResult(int requestCode,int resultCode,Intent result){
        super.onActivityResult(requestCode,resultCode,result);
        if(requestCode==PhoneVoice.DICTATION && resultCode==RESULT_OK && result!=null)voice.transcription(result);
    }
    @Override protected void onDestroy(){voice.close();worker.shutdownNow();view.removeJavascriptInterface("AgentOS");view.destroy();super.onDestroy();}
}
