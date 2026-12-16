package cn.kadian.coach;

import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.MimeTypeMap;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.Collections;

public class MainActivity extends Activity {
    private static final String ORIGIN = "https://appassets.androidplatform.net";
    private static final int PICK_FILE = 42;
    private WebView web;
    private ValueCallback<Uri[]> pendingFile;
    private Uri cameraUri;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        File shared = new File(getCacheDir(), "shared");
        shared.mkdirs();
        File[] old = shared.listFiles();
        if (old != null) for (File file : old) if (System.currentTimeMillis() - file.lastModified() > 86400000L) file.delete();
        web = new WebView(this);
        web.setBackgroundColor(0xfff3f6fa);
        web.setOnApplyWindowInsetsListener((view, insets) -> {
            view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(), insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        setContentView(web);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        // The bundled https origin must be able to reach an explicitly selected LAN http backend.
        // For an internet deployment, configure an https backend.
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        settings.setMediaPlaybackRequiresUserGesture(true);
        web.addJavascriptInterface(new ExportBridge(), "CoachFiles");
        web.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (!"appassets.androidplatform.net".equals(uri.getHost())) return null;
                String path = uri.getPath();
                if (path == null || !path.startsWith("/assets/") || path.contains("..")) return empty();
                String name = path.substring(8);
                if (name.isEmpty()) name = "index.html";
                String extension = MimeTypeMap.getFileExtensionFromUrl(name);
                String mime = MimeTypeMap.getSingleton().getMimeTypeFromExtension(extension);
                if ("js".equals(extension)) mime = "application/javascript";
                if ("css".equals(extension)) mime = "text/css";
                if ("woff2".equals(extension)) mime = "font/woff2";
                if (mime == null) mime = "application/octet-stream";
                try {
                    WebResourceResponse response = new WebResourceResponse(mime, "UTF-8", getAssets().open("web/" + name));
                    response.setResponseHeaders(Collections.singletonMap("X-Content-Type-Options", "nosniff"));
                    return response;
                } catch (IOException exception) { return empty(); }
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                if (ORIGIN.equals(url.getScheme() + "://" + url.getHost())) return false;
                if ("https".equals(url.getScheme()) || "http".equals(url.getScheme())) {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, url)); } catch (Exception ignored) {}
                }
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (pendingFile != null) pendingFile.onReceiveValue(null);
                pendingFile = callback;
                cameraUri = null;
                String[] types = params.getAcceptTypes();
                String mime = types.length > 0 && types[0].contains("pdf") ? "application/pdf" : "image/*";
                Intent gallery = new Intent(Intent.ACTION_GET_CONTENT);
                gallery.addCategory(Intent.CATEGORY_OPENABLE);
                gallery.setType(mime);
                Intent chooser = Intent.createChooser(gallery, "选择学习原稿");
                if ("image/*".equals(mime) && params.isCaptureEnabled()) {
                    Intent camera = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
                    if (camera.resolveActivity(getPackageManager()) != null) {
                        String name = "camera_" + System.currentTimeMillis() + ".jpg";
                        cameraUri = Uri.parse("content://cn.kadian.coach.files/" + name);
                        camera.putExtra(MediaStore.EXTRA_OUTPUT, cameraUri);
                        camera.setClipData(ClipData.newRawUri("camera", cameraUri));
                        camera.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                        try {
                            startActivityForResult(camera, PICK_FILE);
                            return true;
                        } catch (android.content.ActivityNotFoundException | SecurityException unavailable) {
                            cameraUri = null;
                        }
                    }
                    Toast.makeText(MainActivity.this, "相机不可用，请从相册选择图片", Toast.LENGTH_SHORT).show();
                }
                try { startActivityForResult(chooser, PICK_FILE); }
                catch (Exception exception) {
                    pendingFile.onReceiveValue(null); pendingFile = null;
                    Toast.makeText(MainActivity.this, "没有可用的文件选择器", Toast.LENGTH_SHORT).show();
                }
                return true;
            }
        });
        web.loadUrl(ORIGIN + "/assets/index.html");
    }
    private WebResourceResponse empty() {
        return new WebResourceResponse("text/plain", "UTF-8", 404, "Not found", Collections.emptyMap(), new ByteArrayInputStream(new byte[0]));
    }
    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == PICK_FILE && pendingFile != null) {
            Uri uri = null;
            if (result == RESULT_OK) {
                // Prefer the full-size OUTPUT. Some cameras return a different thumbnail URI.
                if (cameraUri != null) {
                    File photo = new File(new File(getCacheDir(), "shared"), cameraUri.getLastPathSegment());
                    if (photo.isFile() && photo.length() > 0) uri = cameraUri;
                }
                if (uri == null && data != null) {
                    uri = data.getData();
                    ClipData clips = data.getClipData();
                    if (uri == null && clips != null && clips.getItemCount() > 0) {
                        uri = clips.getItemAt(0).getUri();
                    }
                }
                if (uri == null) Toast.makeText(this, "没有读取到原图，请重拍或从相册选择", Toast.LENGTH_SHORT).show();
            }
            ValueCallback<Uri[]> callback = pendingFile;
            pendingFile = null; cameraUri = null;
            callback.onReceiveValue(uri != null ? new Uri[]{uri} : null);
        }
    }
    public class ExportBridge {
        @JavascriptInterface public void share(String name, String mime, String content) {
            if (content == null || content.length() > 30_000_000) return;
            String extension = mime.startsWith("application/pdf") ? ".pdf" : mime.startsWith("image/png") ? ".png" : mime.startsWith("application/json") ? ".json" : "";
            if (extension.isEmpty()) return;
            try {
                String safeName = "coach_" + System.currentTimeMillis() + extension;
                File file = new File(new File(getCacheDir(), "shared"), safeName);
                try (FileOutputStream out = new FileOutputStream(file)) { out.write(Base64.decode(content, Base64.DEFAULT)); }
                Uri uri = Uri.parse("content://cn.kadian.coach.files/" + safeName);
                runOnUiThread(() -> {
                    Intent share = new Intent(Intent.ACTION_SEND);
                    share.setType(mime); share.putExtra(Intent.EXTRA_STREAM, uri);
                    share.putExtra(Intent.EXTRA_SUBJECT, name);
                    share.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    startActivity(Intent.createChooser(share, "保存或分享学习资料"));
                });
            } catch (Exception exception) { runOnUiThread(() -> Toast.makeText(MainActivity.this, "文件导出未完成", Toast.LENGTH_SHORT).show()); }
        }
    }
    @Override public void onBackPressed() {
        web.evaluateJavascript("(function(){var chat=document.querySelector('dialog.tutor-window[open]'); if(chat){chat.dispatchEvent(new Event('cancel',{cancelable:true}));return true;} var b=document.querySelector('dialog[open] button[aria-label=\"关闭弹窗\"]'); if(b){b.click();return true;} return false;})()", result -> {
            if ("true".equals(result)) return;
            if (web.canGoBack()) web.goBack();
            else new android.app.AlertDialog.Builder(this).setMessage("退出卡点教练？").setNegativeButton("继续学习", null).setPositiveButton("退出", (dialog, which) -> finish()).show();
        });
    }
    @Override protected void onDestroy() {
        if (pendingFile != null) pendingFile.onReceiveValue(null);
        web.removeJavascriptInterface("CoachFiles"); web.destroy();
        super.onDestroy();
    }
}
