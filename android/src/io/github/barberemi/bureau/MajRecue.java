package io.github.barberemi.bureau;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.widget.Toast;

/** Ce qu'Android répond à la mise à jour : sa demande de confirmation, ou son refus. Jamais ouvert aux autres applis. */
public class MajRecue extends BroadcastReceiver {
    @SuppressWarnings("deprecation")
    @Override public void onReceive(Context c, Intent i) {
        int st = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (st == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent ok = i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (ok != null) c.startActivity(ok.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } else if (st != PackageInstaller.STATUS_SUCCESS && st != PackageInstaller.STATUS_FAILURE_ABORTED) {
            Toast.makeText(c, "Mise à jour refusée par Android.", Toast.LENGTH_LONG).show();
        }
    }
}
