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
import android.view.Gravity;
import android.widget.FrameLayout;
import android.widget.ImageButton;
import android.graphics.drawable.GradientDrawable;
import java.io.File;
import android.webkit.ValueCallback;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.webkit.WebViewAssetLoader;


public class MainActivity extends Activity {
    private static MainActivity live;
    private WebViewAssetLoader loader;
    private static final String TARTIL_INJECT =
        + "(function(){\n"
        + "if(window.__tartilObs)return;window.__tartilObs=1;\n"
        + "if(!window.__tartilPlayGuard){\n"
        + "  window.__tartilPlayGuard=1;\n"
        + "  try{\n"
        + "    var _tp=HTMLMediaElement.prototype.play;\n"
        + "    HTMLMediaElement.prototype.play=function(){\n"
        + "      try{ if(TartilApp.isPlaying()) return Promise.resolve(); }catch(x){}\n"
        + "      return _tp.apply(this,arguments);\n"
        + "    };\n"
        + "  }catch(x){}\n"
        + "}\n"
        + "setInterval(function(){\n"
        + "  var pl=false;\n"
        + "  try{ pl=TartilApp.isPlaying(); }catch(x){}\n"
        + "  if(!pl)return;\n"
        + "  try{\n"
        + "    var ms=document.querySelectorAll('audio,video');\n"
        + "    for(var i=0;i<ms.length;i++){\n"
        + "      if(!ms[i].paused){ try{ ms[i].pause(); }catch(y){} }\n"
        + "    }\n"
        + "  }catch(x){}\n"
        + "},900);\n"
        + "})()";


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

    private static File findDirWith(File dir, String name, int depth) {
        if (depth > 5 || dir == null) return null;
        File[] kids = dir.listFiles();
        if (kids == null) return null;
        for (File f : kids) {
            if (f.isFile() && name.equals(f.getName())) return dir;
        }
        for (File f : kids) {
            if (f.isDirectory()) {
                File r = findDirWith(f, name, depth + 1);
                if (r != null) return r;
            }
        }
        return null;
    }

    public File findPagesDir() {
        try {
            File root = getExternalFilesDir(null);
            if (root == null) return null;
            return findDirWith(root, "page001.png", 0);
        } catch (Throwable t) {
            return null;
        }
    }

    public int lastMushafPage() {
        try {
            int p = getSharedPreferences("tartil", MODE_PRIVATE).getInt("lastPage", -1);
            if (p > 0) return p;
            int q = getSharedPreferences("com.quran.labs.androidquran.per_installation", MODE_PRIVATE)
                .getInt("lastPage", 1);
            return q > 0 ? q : 1;
        } catch (Throwable t) {
            return 1;
        }
    }

    /** هل فيه تلاوة شغالة دلوقتي؟ (AudioService بيكتب الحالة في إعدادات ترتيل) */
    public boolean isPlaying() {
        try {
            return getSharedPreferences("tartil", MODE_PRIVATE).getBoolean("playing", false);
        } catch (Throwable t) {
            return false;
        }
    }

    /** الصفحة اللي الشيخ واقف عليها دلوقتي. */
    public int playingPage() {
        try {
            return getSharedPreferences("tartil", MODE_PRIVATE).getInt("playingPage", 1);
        } catch (Throwable t) {
            return 1;
        }
    }

    public void openMushaf() {
        // التاب السفلي وزرار الشبكة:
        // فيه تلاوة شغالة؟ صفحة الشيخ اللي شغال. مفيش؟ فهرس المصحف (سورة/جزء/مرجعية).
        try {
            if (isPlaying()) {
                openPager(playingPage());
            } else {
                startActivity(new Intent(this, com.quran.labs.androidquran.ui.QuranActivity.class));
            }
        } catch (Throwable ignored) {
        }
    }

    /** نفس سلوك التاب (زرار المصحف في الشبكة). */
    public void openMushafPlaying() {
        openMushaf();
    }

    public void openMushafLast() {
        // كارت المصحف: آخر صفحة وقف عليها، دايماً (سواء فيه تلاوة شغالة أو لأ).
        openPager(lastMushafPage());
    }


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
        public void openMushafLast() {
            MainActivity.this.runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    MainActivity.this.openMushafLast();
                }
            });
        }

        @JavascriptInterface
        public boolean pagesReady() {
            return MainActivity.this.findPagesDir() != null;
        }

        @JavascriptInterface
        public int lastPage() {
            return MainActivity.this.lastMushafPage();
        }

        @JavascriptInterface
        public boolean isPlaying() {
            return MainActivity.this.isPlaying();
        }

        @JavascriptInterface
        public void openMushafPlaying() {
            MainActivity.this.runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    MainActivity.this.openMushafPlaying();
                }
            });
        }

        @JavascriptInterface
        public void openMushaf() {
            MainActivity.this.runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    MainActivity.this.openMushaf();
                }
            });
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

    protected void onCreate(Bundle bundle) {
        super.onCreate(bundle);
        live = this;
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != 0) {
            try {
                requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 77);
            } catch (Exception unused) {
            }
        }
        File pagesDir = findPagesDir();
        WebViewAssetLoader.Builder loaderBuilder = new WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this));
        if (pagesDir != null) {
            loaderBuilder.addPathHandler("/pages/", new WebViewAssetLoader.InternalStoragePathHandler(this, pagesDir));
        }
        this.loader = loaderBuilder.build();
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
                view.evaluateJavascript(TARTIL_INJECT, null);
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
        FrameLayout root = new FrameLayout(this);
        root.addView(this.web, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);
        this.web.addJavascriptInterface(new Bridge(), "TartilApp");
        this.web.loadUrl("https://appassets.androidplatform.net/assets/index.html");
        // جاي من إشعار التلاوة؟ نفتح صفحة الشيخ فوق شاشة ترتيل عشان الرجوع يرجّع لترتيل
        try {
            final int pg = getIntent().getIntExtra("mushafPage", -1);
            if (pg > 0) {
                getIntent().removeExtra("mushafPage");
                this.handler.postDelayed(new Runnable() {
                    @Override
                    public void run() {
                        openPager(pg);
                    }
                }, 400L);
            }
        } catch (Throwable ignored) {
        }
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
        try {
            if (this.web != null) {
                this.web.evaluateJavascript("window.__tartilInject&&window.__tartilInject()", null);
            }
        } catch (Throwable ignored) {
        }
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

    /**
     * يفتح شاشة القراءة على صفحة محددة، وبيسيب فهرس المصحف على الستاك تحتها
     * عشان الرجوع من القراءة يرجّع للفهرس، ومن الفهرس للرئيسية — مهما كانت نقطة الدخول.
     */
    public void openPager(int page) {
        try {
            Intent idx = new Intent(this, com.quran.labs.androidquran.ui.QuranActivity.class);
            idx.addFlags(Intent.FLAG_ACTIVITY_NO_ANIMATION);
            startActivity(idx);
        } catch (Throwable ignored) {
        }
        try {
            Intent i = new Intent(this, com.quran.labs.androidquran.ui.PagerActivity.class);
            i.putExtra("page", page);
            startActivity(i);
        } catch (Throwable ignored) {
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        try {
            int pg = intent.getIntExtra("mushafPage", -1);
            if (pg > 0) {
                intent.removeExtra("mushafPage");
                openPager(pg);
            }
        } catch (Throwable ignored) {
        }
    }

    @Override
    public void onBackPressed() {
        final WebView webView = this.web;
        if (webView == null) {
            super.onBackPressed();
            return;
        }
        // ستاك التنقل داخل الويب الأول (خطوة خطوة)
        if (webView.canGoBack()) {
            webView.goBack();
            return;
        }
        // تبديل التابات مش بيتحط على الستاك، فلو إحنا في تاب غير الرئيسية نرجع للرئيسية بدل الخروج
        try {
            webView.evaluateJavascript(
                "(function(){var b=document.querySelector('.nav-item.on');var t=b&&b.dataset.tab;"
                + "if(t&&t!=='home'){var h=document.querySelector('.nav-item[data-tab=\"home\"]');"
                + "if(h){h.click();return '1';}}return '0';})()",
                new ValueCallback<String>() {
                    @Override
                    public void onReceiveValue(String value) {
                        if (value == null || !value.contains("1")) {
                            MainActivity.this.finish();
                        }
                    }
                });
        } catch (Throwable t) {
            super.onBackPressed();
        }
    }
}
