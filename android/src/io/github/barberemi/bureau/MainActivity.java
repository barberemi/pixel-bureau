package io.github.barberemi.bureau;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.window.OnBackInvokedDispatcher;

/** L'écran unique : poche/ dans une WebView. La page reste celle de GitHub Pages, donc à jour sans refaire l'APK. */
public class MainActivity extends Activity {
    private WebView web;
    private String base;        // adresse de l'appli (réglage poche.app à la fabrication)
    private boolean secours;    // sans réseau : un seul essai avec la copie gardée

    @Override protected void onCreate(Bundle etat) {
        super.onCreate(etat);
        base = getString(R.string.app);
        web = new WebView(this);
        web.setBackgroundColor(getColor(R.color.nuit));
        FrameLayout cadre = new FrameLayout(this);
        cadre.setBackgroundColor(getColor(R.color.nuit));
        cadre.addView(web);
        setContentView(cadre);
        if (Build.VERSION.SDK_INT >= 30) {  // Android 15 et plus dessine sous les barres : la page reste entre elles, au-dessus du clavier
            getWindow().setDecorFitsSystemWindows(false);
            cadre.setOnApplyWindowInsetsListener((View v, WindowInsets w) -> {
                Insets i = w.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                v.setPadding(i.left, i.top, i.right, i.bottom);
                return WindowInsets.CONSUMED;
            });
        }
        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::retour);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);  // l'appairage et les derniers choix (localStorage)
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        web.addJavascriptInterface(new Pont(this, web), "BureauAndroid");
        web.setWebViewClient(new Client());
        if (!lien(getIntent())) web.loadUrl(base);
    }

    @Override protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        lien(i);
    }

    /** Un lien reçu (notification, « Relier l'appli ») : seule son ancre est reprise, jamais une autre adresse. */
    private boolean lien(Intent i) {
        Uri u = i == null ? null : i.getData();
        if (u == null) return false;
        String a = "bureau".equals(u.getScheme()) ? u.getQueryParameter("l") : dans(u) ? u.getEncodedFragment() : null;
        if (a == null || !a.matches("[A-Za-z0-9_.~%&=+:/|-]{1,600}")) return false;
        if (a.startsWith("t=")) {  // une clé : on demande, un autre site pourrait envoyer la sienne
            if (web.getUrl() == null) web.loadUrl(base);
            new AlertDialog.Builder(this).setTitle("Relier l'appli ?")
                .setMessage("Ce lien relie l'appli à un Bureau et remplace celui d'avant. Accepte seulement si tu viens de le demander.")
                .setPositiveButton("Relier", (d, n) -> web.loadUrl(base + "#" + a))
                .setNegativeButton("Annuler", null).show();
            return true;
        }
        web.loadUrl(base + "#" + a);
        return true;
    }

    private boolean dans(Uri u) {
        Uri b = Uri.parse(base);
        return "https".equals(u.getScheme()) && b.getAuthority().equals(u.getAuthority()) && String.valueOf(u.getPath()).equals(b.getPath());
    }

    /** Retour : la page ferme sa feuille ou revient à l'accueil ; sinon l'appli passe derrière. */
    private void retour() {
        web.evaluateJavascript("!!(window.bureauRetour&&window.bureauRetour())", r -> { if (!"true".equals(r)) moveTaskToBack(true); });
    }

    @Override public void onBackPressed() { retour(); }  // Android 12 et avant

    @Override protected void onDestroy() {
        web.destroy();
        super.onDestroy();
    }

    private class Client extends WebViewClient {
        /** Rien d'autre que l'appli ne s'ouvre ici : le pont natif n'est jamais offert à un autre site. */
        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            if (dans(r.getUrl())) return false;
            try { startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl())); } catch (ActivityNotFoundException e) { /* pas d'appli pour ce lien */ }
            return true;
        }

        @Override public void onPageFinished(WebView v, String url) {
            v.getSettings().setCacheMode(WebSettings.LOAD_DEFAULT);
        }

        @Override public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            if (!r.isForMainFrame() || isFinishing()) return;
            v.post(() -> {
                if (!secours) {  // sans réseau : la dernière copie gardée par la WebView
                    secours = true;
                    v.getSettings().setCacheMode(WebSettings.LOAD_CACHE_ELSE_NETWORK);
                    v.loadUrl(base);
                    return;
                }
                secours = false;
                v.loadData("<body style='background:%23151826'>", "text/html", "utf-8");
                new AlertDialog.Builder(MainActivity.this).setTitle("Pas de réseau")
                    .setMessage("L'appli n'a pas pu s'ouvrir, et aucune copie n'est gardée sur ce téléphone.")
                    .setPositiveButton("Réessayer", (d, n) -> v.loadUrl(base)).setCancelable(false).show();
            });
        }
    }
}
