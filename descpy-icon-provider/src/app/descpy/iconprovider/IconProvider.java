package app.descpy.iconprovider;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.os.Binder;
import android.os.Bundle;
import android.util.Base64;

import java.io.ByteArrayOutputStream;

public final class IconProvider extends ContentProvider {
    // Process.SHELL_UID is public on newer SDKs, but was hidden at our minimum API.
    private static final int SHELL_UID = 2000;
    private static final String METHOD = "icons_v1";
    private static final int SIZE = 64;
    private static final int MAX_PNG_BYTES = 20 * 1024;

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public Bundle call(String method, String argument, Bundle extras) {
        // ContentProvider.call does not enforce operation-specific read permissions.
        if (Binder.getCallingUid() != SHELL_UID) {
            throw new SecurityException("Only the Android debugging shell may read icons");
        }
        if (!METHOD.equals(method) || (extras != null && !extras.isEmpty())) {
            throw new IllegalArgumentException("Unsupported icon request");
        }
        Context context = getContext();
        if (context == null) {
            throw new IllegalStateException("Icon provider is not attached");
        }
        PackageManager manager = context.getPackageManager();
        StringBuilder icons = new StringBuilder();

        for (String packageName : IconRequest.parse(argument)) {
            byte[] png;
            try {
                Drawable icon = launcherIcon(manager, packageName, Intent.CATEGORY_LAUNCHER);
                if (icon == null) {
                    icon = launcherIcon(manager, packageName, Intent.CATEGORY_LEANBACK_LAUNCHER);
                }
                png = icon == null ? null : render(icon);
            } catch (RuntimeException e) {
                // One removed, malformed or otherwise unreadable icon does not spoil the batch.
                continue;
            }
            if (png != null) {
                if (icons.length() != 0) {
                    icons.append(',');
                }
                icons.append(packageName).append(':').append(Base64.encodeToString(png, Base64.NO_WRAP));
            }
        }

        Bundle result = new Bundle();
        result.putString("icons", icons.toString());
        return result;
    }

    private static Drawable launcherIcon(PackageManager manager, String packageName, String category) {
        Intent intent = new Intent(Intent.ACTION_MAIN).addCategory(category).setPackage(packageName);
        for (ResolveInfo activity : manager.queryIntentActivities(intent, 0)) {
            if (activity.activityInfo != null && packageName.equals(activity.activityInfo.packageName)) {
                if (activity.getIconResource() != 0) {
                    Drawable icon = activity.loadIcon(manager);
                    if (icon != null) {
                        return icon;
                    }
                }
            }
        }
        return null;
    }

    private static byte[] render(Drawable drawable) {
        Bitmap bitmap = Bitmap.createBitmap(SIZE, SIZE, Bitmap.Config.ARGB_8888);
        try {
            // Preserve aspect ratio for legacy icons. A missing intrinsic size means a square canvas.
            int width = drawable.getIntrinsicWidth();
            int height = drawable.getIntrinsicHeight();
            if (width <= 0 || height <= 0) {
                width = SIZE;
                height = SIZE;
            }
            double scale = (double) SIZE / Math.max(width, height);
            int w = Math.max(1, (int) Math.round(width * scale));
            int h = Math.max(1, (int) Math.round(height * scale));
            int left = (SIZE - w) / 2;
            int top = (SIZE - h) / 2;
            drawable.setBounds(left, top, left + w, top + h);
            drawable.draw(new Canvas(bitmap));
            ByteArrayOutputStream data = new ByteArrayOutputStream();
            if (!bitmap.compress(Bitmap.CompressFormat.PNG, 100, data) || data.size() > MAX_PNG_BYTES) {
                return null;
            }
            return data.toByteArray();
        } finally {
            bitmap.recycle();
        }
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection,
            String[] selectionArgs, String sortOrder) {
        throw new UnsupportedOperationException();
    }

    @Override
    public String getType(Uri uri) {
        return null;
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        throw new UnsupportedOperationException();
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        throw new UnsupportedOperationException();
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) {
        throw new UnsupportedOperationException();
    }
}
