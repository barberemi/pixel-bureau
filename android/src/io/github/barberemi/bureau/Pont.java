package io.github.barberemi.bureau;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.net.Uri;
import android.provider.Settings;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Ce que la page demande à Android (window.BureauAndroid) : envoyer une commande signée, et se mettre à jour. */
class Pont {
    private final Activity act;
    private final WebView web;
    private final ExecutorService fond = Executors.newSingleThreadExecutor();

    Pont(Activity act, WebView web) { this.act = act; this.web = web; }

    @JavascriptInterface public int version() {
        try { return act.getPackageManager().getPackageInfo(act.getPackageName(), 0).versionCode; } catch (Exception e) { return 0; }
    }

    /** POST vers le sujet des réponses, et lui seul. Réponse : bureauReponse(id, code HTTP), 0 sans réseau. */
    @JavascriptInterface public void envoyer(String id, String url, String corps) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,40}")) return;
        if (url == null || corps == null || corps.length() > 8000 || !url.matches("https://[A-Za-z0-9.:-]+(/[A-Za-z0-9._-]+)*/[A-Za-z0-9_-]{1,64}-rep")) { js("bureauReponse", id, 0); return; }
        fond.execute(() -> {
            int code = 0;
            HttpURLConnection c = null;
            try {
                c = (HttpURLConnection) new URL(url).openConnection();
                c.setConnectTimeout(10000);
                c.setReadTimeout(10000);
                c.setRequestMethod("POST");
                c.setDoOutput(true);
                c.setInstanceFollowRedirects(false);
                c.setRequestProperty("Content-Type", "text/plain; charset=utf-8");
                c.setRequestProperty("User-Agent", "bureau-de-poche-android/" + version());
                try (OutputStream o = c.getOutputStream()) { o.write(corps.getBytes(StandardCharsets.UTF_8)); }
                code = c.getResponseCode();
            } catch (IOException e) { code = 0; } finally { if (c != null) c.disconnect(); }
            js("bureauReponse", id, code);
        });
    }

    /** Télécharge l'APK de cette version (GitHub Releases du dépôt seulement) et le confie à Android, qui demande
     *  confirmation et refuse une autre signature. Avancement : bureauMaj(texte). */
    @JavascriptInterface public void installer(int version) {
        if (version <= version()) return;
        if (!act.getPackageManager().canRequestPackageInstalls()) {
            maj("Autorise « Bureau » à installer, puis reviens et touche encore Mettre à jour.");
            act.runOnUiThread(() -> act.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + act.getPackageName()))));
            return;
        }
        maj("Téléchargement…");
        fond.execute(() -> {
            PackageInstaller pi = act.getPackageManager().getPackageInstaller();
            int id = -1;
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(act.getString(R.string.versions) + version + "/bureau-de-poche.apk").openConnection();
                c.setConnectTimeout(15000);
                c.setReadTimeout(30000);
                if (c.getResponseCode() != 200) throw new IOException("pas encore publiée (" + c.getResponseCode() + ")");
                PackageInstaller.SessionParams p = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                p.setAppPackageName(act.getPackageName());
                id = pi.createSession(p);
                try (PackageInstaller.Session s = pi.openSession(id)) {
                    try (InputStream in = c.getInputStream(); OutputStream out = s.openWrite("bureau", 0, -1)) {
                        byte[] b = new byte[65536];
                        for (int n; (n = in.read(b)) > 0; ) out.write(b, 0, n);
                        s.fsync(out);
                    }
                    int f = PendingIntent.FLAG_UPDATE_CURRENT | (android.os.Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
                    s.commit(PendingIntent.getBroadcast(act, id, new Intent(act, MajRecue.class), f).getIntentSender());
                }
                maj("Confirme l'installation.");
            } catch (Exception e) {
                if (id >= 0) try { pi.abandonSession(id); } catch (Exception x) { /* déjà close */ }
                maj("Mise à jour impossible : " + (e instanceof IOException && e.getMessage() != null && e.getMessage().startsWith("pas") ? e.getMessage() : "vérifie le réseau") + ".");
            }
        });
    }

    private void maj(String texte) { js("bureauMaj", texte, null); }

    private void js(String f, String a, Integer n) {
        String q = org.json.JSONObject.quote(a);
        act.runOnUiThread(() -> { if (!act.isDestroyed()) web.evaluateJavascript("window." + f + "&&window." + f + "(" + q + (n == null ? "" : "," + n) + ")", null); });
    }
}
