package io.github.tmoreleng.rp6companion;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.util.Base64;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public final class MainActivity extends Activity {
    private static final String BASE = "https://appassets.androidplatform.net/";
    private static final int PICK = 53;
    private static final String[] PACKAGES = {
        "org.dolphinemu.dolphinemu", "org.ppsspp.ppsspp", "org.ppsspp.ppssppgold",
        "org.azahar_emu.azahar", "io.github.lime3ds.android", "info.cemu.cemu",
        "dev.eden.eden_emulator", "aenu.aps3e", "xyz.aethersx2.android",
        "xyz.aethersx2.tturnip", "xyz.aethersx2.cturnip", "org.vita3k.emulator",
        "com.github.stenzek.duckstation", "org.citra.citra_emu", "me.magnum.melonds",
        "com.flycast.emulator"
    };
    private WebView browser;
    private Button pick, emulators, language;
    private boolean fr, ready;
    private String library;
    private String tr(String en, String french) {return fr ? french : en;}
    private void notice(String text) {Toast.makeText(this, text, Toast.LENGTH_LONG).show();}
    private Button button(LinearLayout bar, View.OnClickListener action, int weight) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setPadding(4,4,4,4);
        b.setOnClickListener(action);
        bar.addView(b,new LinearLayout.LayoutParams(0,-2,weight));
        return b;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        fr = getSharedPreferences("ui",MODE_PRIVATE).getBoolean("fr","fr".equals(Locale.getDefault().getLanguage()));
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setOnApplyWindowInsetsListener((v,insets)->{
            v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                         insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        LinearLayout bar = new LinearLayout(this);
        pick = button(bar,v->importList(),4);
        emulators = button(bar,v->showApps(),4);
        language = button(bar,v->{
            fr = !fr;
            getSharedPreferences("ui",MODE_PRIVATE).edit().putBoolean("fr",fr).apply();
            load();
        },2);
        page.addView(bar,new LinearLayout.LayoutParams(-1,-2));
        browser = new WebView(this);
        WebSettings settings = browser.getSettings();
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setBlockNetworkLoads(true);
        settings.setJavaScriptEnabled(true);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        browser.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){return true;}
            @Override public void onPageFinished(WebView w,String url) {
                if(!BASE.equals(url))return;
                ready=true;
                language.setEnabled(true);
                pick.setEnabled(true);
                if(library!=null) applyList(library);
            }
        });
        page.addView(browser,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(page);
        load();
    }
    private void load() {
        ready=false;
        language.setEnabled(false);
        pick.setEnabled(false);
        language.setText(fr?"EN":"FR");
        pick.setText(tr("Import list","Importer la liste"));
        emulators.setText(tr("My apps","Mes applis"));
        try {
            byte[] data = read(getAssets().open(fr?"fr.html":"en.html"),1048576);
            browser.loadDataWithBaseURL(BASE,new String(data, StandardCharsets.UTF_8),"text/html",null,BASE);
        } catch(IOException e) {
            notice(tr("Guide unavailable","Guide indisponible"));
        }
    }
    private byte[] read(InputStream stream,int limit) throws IOException {
        if(stream==null)throw new IOException();
        try(InputStream in=stream; ByteArrayOutputStream data=new ByteArrayOutputStream()){
            byte[] buf = new byte[8192];
            int n;
            while((n=in.read(buf))!=-1) {
                if(n==0||data.size()+n>limit)throw new IOException();
                data.write(buf,0,n);
            }
            return data.toByteArray();
        }
    }
    private void importList(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
        i.putExtra(Intent.EXTRA_LOCAL_ONLY,true);
        try{startActivityForResult(i,PICK);}catch(ActivityNotFoundException e){
            notice(tr("No document picker","Sélecteur de fichiers indisponible"));
        }
    }
    private void applyList(String encoded) {
        // Only Base64.NO_WRAP output is embedded. The page checks the full schema and built-in IDs.
        browser.evaluateJavascript("window.importCards('"+encoded+"')",ok->{
            if("true".equals(ok))library=encoded;
        });
    }
    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if(request!=PICK||result!=RESULT_OK||data==null)return;
        Uri uri=data.getData();
        if(uri==null||!"content".equals(uri.getScheme()))return;
        new Thread(()->{
            try {
                byte[] raw=read(getContentResolver().openInputStream(uri),65536);
                String encoded=Base64.encodeToString(raw,Base64.NO_WRAP);
                runOnUiThread(()->{
                    if(!isDestroyed()&&ready)applyList(encoded);
                });
            }catch(IOException|RuntimeException e){
                runOnUiThread(()->notice(tr("Choose rp6-games.json (64 KiB max).","Choisis rp6-games.json (64 Kio max.).")));
            }
        }).start();
    }
    private void showApps(){
        ActivityManager.MemoryInfo info=new ActivityManager.MemoryInfo();
        getSystemService(ActivityManager.class).getMemoryInfo(info);
        String model=Build.MODEL+" · Android "+Build.VERSION.RELEASE+
            String.format(Locale.getDefault()," · %.1f ",info.totalMem/1073741824.0)+tr("GiB","Gio");
        ArrayList<Intent> intents=new ArrayList<>();
        ArrayList<String> labels=new ArrayList<>();
        for(String pkg:PACKAGES){
            Intent i=getPackageManager().getLaunchIntentForPackage(pkg);
            if(i==null||i.getComponent()==null||!pkg.equals(i.getComponent().getPackageName()))continue;
            try{
                String label=getPackageManager().getApplicationLabel(getPackageManager().getApplicationInfo(pkg,0)).toString();
                intents.add(i);
                labels.add(label+"\n"+pkg);
            }catch(android.content.pm.PackageManager.NameNotFoundException ignored){}
        }
        AlertDialog.Builder b=new AlertDialog.Builder(this).setTitle(model).setNegativeButton(android.R.string.cancel,null);
        if(labels.isEmpty()) b.setMessage(tr("No supported launcher detected.","Aucun lanceur reconnu."));
        else b.setItems(labels.toArray(new String[0]),(d,n)->{
            try{startActivity(intents.get(n));}catch(ActivityNotFoundException|SecurityException e){
                notice(tr("Could not open this app.","Impossible d’ouvrir cette application."));
            }
        });
        b.show();
    }
    @Override protected void onDestroy(){
        ready=false;
        browser.destroy();
        super.onDestroy();
    }
}
