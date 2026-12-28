/* ترتيل — غلاف الويب (MainActivity) كما في الإصدار 1.3.5. */
package com.tartilquran.app;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.webkit.WebViewAssetLoader;


public class MainActivity extends Activity {
    private static MainActivity live;
    private WebViewAssetLoader loader;
    private WebView web;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private boolean ticking = false;
    private final Runnable ticker = new Runnable() { 
        @Override
        public void run() {
            if (MainActivity.this.web != null) {
                try {
                    MainActivity.this.web.evaluateJavascript("window.TartilNative&&window.TartilNative.tick()", null);
                } catch (Exception unused) {
                }
            }
            if (MainActivity.this.ticking) {
                MainActivity.this.handler.postDelayed(this, 1000L);
            }
        }
    };

    public class Bridge {
        public Bridge() {
        }

        @JavascriptInterface
        public String versionCode() {
            try {
                return String.valueOf(MainActivity.this.getPackageManager().getPackageInfo(MainActivity.this.getPackageName(), 0).versionCode);
            } catch (Exception unused) {
                return "0";
            }
        }

        @JavascriptInterface
        public String versionName() {
            try {
                return MainActivity.this.getPackageManager().getPackageInfo(MainActivity.this.getPackageName(), 0).versionName;
            } catch (Exception unused) {
                return "";
            }
        }

        @JavascriptInterface
        public void openExternal(final String str) {
            MainActivity.this.runOnUiThread(new Runnable() { 
                @Override
                public void run() {
                    try {
                        Intent intent = new Intent("android.intent.action.VIEW", Uri.parse(str));
                        intent.addFlags(268435456);
                        MainActivity.this.startActivity(intent);
                    } catch (Exception unused) {
                    }
                }
            });
        }

        @JavascriptInterface
        public void setState(String str) {
            PlaybackService.pushState(MainActivity.this, str);
        }

        @JavascriptInterface
        public void extPaused() {
            PlaybackService.onExternalPause();
        }

        @JavascriptInterface
        public void userPaused() {
            PlaybackService.onUserPause();
        }

        @JavascriptInterface
        public void busy(final boolean z, final boolean z2) {
            MainActivity.this.runOnUiThread(new Runnable() { 
                @Override
                public void run() {
                    Intent intent = new Intent(MainActivity.this, (Class<?>) PlaybackService.class);
                    try {
                        if (z || z2) {
                            intent.setAction(PlaybackService.ACTION_ENSURE);
                            intent.putExtra("playing", z);
                            intent.putExtra("downloading", z2);
                            try {
                                if (Build.VERSION.SDK_INT >= 26) {
                                    MainActivity.this.startForegroundService(intent);
                                } else {
                                    MainActivity.this.startService(intent);
                                }
                            } catch (Exception unused) {
                                MainActivity.this.startService(intent);
                            }
                        } else {
                            if (!PlaybackService.isLive()) {
                                return;
                            }
                            intent.setAction(PlaybackService.ACTION_IDLE);
                            MainActivity.this.startService(intent);
                        }
                    } catch (Exception unused2) {
                    }
                }
            });
        }
    }

    static void exec(final String str) {
        MainActivity mainActivity = live;
        if (mainActivity == null) {
            return;
        }
        mainActivity.runOnUiThread(new Runnable() { 
            @Override
            public void run() {
                try {
                    if (mainActivity.web != null) {
                        mainActivity.web.evaluateJavascript(str, null);
                    }
                } catch (Exception unused) {
                }
            }
        });
    }

    @Override
    protected void onCreate(Bundle bundle) {
        super.onCreate(bundle);
        live = this;
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != 0) {
            try {
                requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 77);
            } catch (Exception unused) {
            }
        }
        this.loader = new WebViewAssetLoader.Builder().addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this)).build();
        WebView webView = new WebView(this);
        this.web = webView;
        webView.setBackgroundColor(Color.parseColor("#0B1512"));
        WebSettings settings = this.web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setCacheMode(-1);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        if (Build.VERSION.SDK_INT >= 26) {
            try {
                this.web.setRendererPriorityPolicy(2, false);
            } catch (Exception unused2) {
            }
        }
        this.web.setWebViewClient(new WebViewClient() { 
            @Override // android.webkit.WebViewClient
            public WebResourceResponse shouldInterceptRequest(WebView webView2, WebResourceRequest webResourceRequest) {
                return MainActivity.this.loader.shouldInterceptRequest(webResourceRequest.getUrl());
            }

            @Override // android.webkit.WebViewClient
            public void onPageFinished(WebView view, String url) {
                // على الشاشات الكبيرة (تابلت) نحصر المحتوى في عمود بعرض الموبايل ونوسّطه،
                // فالشكل يفضل نفسه بالحرف زي الموبايل بدل ما يتمدد.
                view.evaluateJavascript(
                    "(function(){if(document.getElementById('tartil-wide'))return;"
                    + "var s=document.createElement('style');s.id='tartil-wide';"
                    + "s.textContent='@media (min-width:600px){html{background:#0A1210}"
                    + "body{max-width:480px;margin:0 auto;min-height:100vh;box-shadow:0 0 80px rgba(0,0,0,.55);}"
                    + "#nav{max-width:480px;left:50%;transform:translateX(-50%);}}';"
                    + "document.head.appendChild(s);})()", null);
            }

            @Override // android.webkit.WebViewClient
            public boolean shouldOverrideUrlLoading(WebView webView2, WebResourceRequest webResourceRequest) {
                String host = webResourceRequest.getUrl().getHost();
                if (host != null && host.endsWith(WebViewAssetLoader.DEFAULT_DOMAIN)) {
                    return false;
                }
                try {
                    MainActivity.this.startActivity(new Intent("android.intent.action.VIEW", webResourceRequest.getUrl()));
                    return true;
                } catch (Exception unused3) {
                    return true;
                }
            }
        });
        setContentView(this.web);
        this.web.addJavascriptInterface(new Bridge(), "TartilApp");
        this.web.loadUrl("https://appassets.androidplatform.net/assets/index.html");
        goFullscreen();
        this.ticking = true;
        this.handler.postDelayed(this.ticker, 1500L);
    }

    private void goFullscreen() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController insetsController = getWindow().getInsetsController();
            if (insetsController != null) {
                insetsController.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                insetsController.setSystemBarsBehavior(2);
                return;
            }
            return;
        }
        getWindow().getDecorView().setSystemUiVisibility(4358);
    }

    @Override
    protected void onResume() {
        super.onResume();
        live = this;
        WebView webView = this.web;
        if (webView != null) {
            try {
                webView.onResume();
            } catch (Exception unused) {
            }
        }
        if (this.ticking) {
            return;
        }
        this.ticking = true;
        this.handler.postDelayed(this.ticker, 200L);
    }

    @Override
    protected void onDestroy() {
        this.ticking = false;
        this.handler.removeCallbacks(this.ticker);
        if (live == this) {
            live = null;
        }
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        WebView webView = this.web;
        if (webView == null || !webView.canGoBack()) {
            super.onBackPressed();
        } else {
            this.web.goBack();
        }
    }
}
