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
        "(function(){"
        + "if(window.__tartilObs)return;window.__tartilObs=1;"
        + "function inject(){"
        + "if(window.__tartilBusy)return;window.__tartilBusy=1;setTimeout(function(){window.__tartilBusy=0;},150);"
        + "var nav=document.getElementById('nav');"
        + "var tabEl=document.getElementById('tartilMushafTab');if(tabEl&&tabEl.classList.contains('on'))tabEl.classList.remove('on');"
        + "if(nav&&!document.getElementById('tartilMushafTab')){"
        + "var b=document.createElement('button');b.type='button';b.className='nav-item';b.id='tartilMushafTab';"
        + "b.setAttribute('data-tab','mushaf-native');"
        + "b.innerHTML='<span class=\"nav-ic\"><svg class=\"ic\"><use href=\"#i-book\"/></svg></span><span class=\"nav-l\">المصحف</span>';"
        + "b.classList.remove('on');"
        + "b.addEventListener('click',function(e){e.preventDefault();try{TartilApp.openMushaf();}catch(x){}});"
        + "if(nav.children.length>1){nav.insertBefore(b,nav.children[1]);}else{nav.appendChild(b);}}"
        + "var sc=document.querySelector('.shortcuts');"
        + "if(sc){}"
        + "if(sc&&!document.getElementById('tartilMushafTile')){"
        + "var t=document.createElement('button');t.type='button';t.className='sc';t.id='tartilMushafTile';"
        + "t.style.gridColumn='1/-1';t.style.flexDirection='row';t.style.justifyContent='space-between';t.style.padding='10px 12px';t.style.gap='8px';"
        + "t.innerHTML='<span style=\"display:flex;align-items:center;gap:10px\"><span class=\"ic-wrap\" style=\"width:40px;height:40px\"><svg class=\"ic\"><use href=\"#i-book\"/></svg></span><span style=\"text-align:right\"><span class=\"l\" style=\"font-size:12.5px;color:#F3EFE3;display:block\">المصحف</span><span class=\"n\" style=\"font-size:10px;margin-top:1px;display:block\">الفهرس · سورة وجزء ومرجعية</span></span></span><span style=\"color:#8B9C93\"><svg class=\"ic\" viewBox=\"0 0 24 24\" width=\"16\" height=\"16\"><path fill=\"none\" stroke=\"currentColor\" stroke-width=\"2\" d=\"M9 6l6 6-6 6\"/></svg></span>';"
        + "t.addEventListener('click',function(e){e.preventDefault();try{TartilApp.openMushafPlaying();}catch(x){}});"
        + "sc.insertBefore(t,sc.firstChild);}"
        + "var hero=document.querySelector('.hero');"
        + "var c=document.getElementById('tartilMushafCard');"
        + "var fresh=!c;"
        + "if(hero){"
        + "if(fresh){c=document.createElement('div');c.className='hero';c.id='tartilMushafCard';}"
        + "var lp=1;try{lp=TartilApp.lastPage();}catch(x){}"
        + "var SF=[1,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,4,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,5,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,6,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,7,8,8,8,8,8,8,8,8,8,8,9,9,9,9,9,9,9,9,9,9,9,9,9,9,9,9,9,9,9,9,9,10,10,10,10,10,10,10,10,10,10,10,10,10,10,11,11,11,11,11,11,11,11,11,11,11,11,11,11,12,12,12,12,12,12,12,12,12,12,12,12,12,13,13,13,13,13,13,13,14,14,14,14,14,14,15,15,15,15,15,15,16,16,16,16,16,16,16,16,16,16,16,16,16,16,17,17,17,17,17,17,17,17,17,17,17,17,18,18,18,18,18,18,18,18,18,18,18,19,19,19,19,19,19,19,19,20,20,20,20,20,20,20,20,20,21,21,21,21,21,21,21,21,21,21,22,22,22,22,22,22,22,22,22,22,23,23,23,23,23,23,23,23,24,24,24,24,24,24,24,24,24,24,25,25,25,25,25,25,25,26,26,26,26,26,26,26,26,26,26,27,27,27,27,27,27,27,27,27,28,28,28,28,28,28,28,28,28,28,28,29,29,29,29,29,29,29,29,30,30,30,30,30,30,31,31,31,31,32,32,32,33,33,33,33,33,33,33,33,33,33,34,34,34,34,34,34,34,35,35,35,35,35,35,36,36,36,36,36,37,37,37,37,37,37,37,38,38,38,38,38,38,39,39,39,39,39,39,39,39,39,40,40,40,40,40,40,40,40,40,41,41,41,41,41,41,42,42,42,42,42,42,42,43,43,43,43,43,43,44,44,44,45,45,45,45,46,46,46,46,47,47,47,47,48,48,48,48,48,49,49,50,50,50,51,51,51,52,52,53,53,53,54,54,54,55,55,55,56,56,56,57,57,57,57,58,58,58,58,59,59,59,60,60,60,61,62,62,63,64,64,65,65,66,66,67,67,67,68,68,69,69,70,70,71,72,72,73,73,74,74,75,76,76,77,78,78,79,80,81,82,83,83,85,86,87,89,89,91,92,95,97,98,100,103,106,109,112];"
        + "var JS=[1,22,42,62,82,102,122,142,162,182,202,222,242,262,282,302,322,342,362,382,402,422,442,462,482,502,522,542,562,582];"
        + "var su=SF[Math.min(603,Math.max(0,lp-1))]||1;"
        + "var jz=1;for(var i=0;i<JS.length;i++){if(lp>=JS[i])jz=i+1;}"
        + "var sn='سورة '+su;try{if(typeof surahName==='function')sn='سورة '+surahName(su);}catch(x){}"
        + "var ready=false;try{ready=TartilApp.pagesReady();}catch(x){}"
        + "var thumb='https://appassets.androidplatform.net/pages/page'+('00'+lp).slice(-3)+'.png';"
        + "var artInner=ready?('<img src=\"'+thumb+'\" style=\"width:100%;height:100%;object-fit:cover;border-radius:12px\">')"
        + ":'<div style=\"width:100%;height:100%;border-radius:12px;border:1px solid rgba(214,179,108,.5);display:flex;align-items:center;justify-content:center;color:#D6B36C;font-size:20px\">'+lp+'</div>';"
        + "var key=lp+'|'+(ready?1:0);"
        + "if(c.getAttribute('data-k')!==key){c.setAttribute('data-k',key);"
        + "c.innerHTML='<div class=\"glow\"></div><div class=\"art\">'+artInner+'</div>"
        + "<div class=\"info\"><div class=\"k\">المصحف<span class=\"tartil-wave\"><i></i><i></i><i></i><i></i><i></i></span></div><div class=\"h\">وقفت في صفحة '+lp+'</div><div class=\"s\">'+sn+' · جزء '+jz+'</div></div>';}"
        + "if(!c.__bound){c.__bound=1;c.addEventListener('click',function(e){e.preventDefault();try{TartilApp.openMushafLast();}catch(x){}});}"
        + "try{if(TartilApp.isPlaying())c.classList.add('playing');else c.classList.remove('playing');}catch(x){}"
        + "if(fresh){hero.parentNode.insertBefore(c,hero);}}"
        + "var mp=document.getElementById('miniPlay');var hb=document.querySelector('.hero .play');"
        + "if(mp&&hb&&hb.innerHTML!==mp.innerHTML){hb.innerHTML=mp.innerHTML;}"
        + "}"
        + "if(!document.getElementById('tartilStyle')){var st=document.createElement('style');st.id='tartilStyle';"
        + "st.textContent='#tartilMushafCard .tartil-wave{display:none;align-items:flex-end;gap:2px;height:12px;margin-inline-start:6px;vertical-align:middle}'"
        + "+'#tartilMushafCard.playing .tartil-wave{display:inline-flex}'"
        + "+'#tartilMushafCard .tartil-wave i{width:3px;border-radius:2px;background:#D6B36C;height:5px;animation:tartilEq .85s ease-in-out infinite alternate}'"
        + "+'#tartilMushafCard .tartil-wave i:nth-child(2){animation-delay:.15s}'"
        + "+'#tartilMushafCard .tartil-wave i:nth-child(3){animation-delay:.3s}'"
        + "+'#tartilMushafCard .tartil-wave i:nth-child(4){animation-delay:.45s}'"
        + "+'#tartilMushafCard .tartil-wave i:nth-child(5){animation-delay:.6s}'"
        + "+'@keyframes tartilEq{from{height:4px}to{height:12px}}';"
        + "document.head.appendChild(st);}"
        + "window.__tartilInject=inject;inject();"
        + "if(!window.__tartilPlayGuard){window.__tartilPlayGuard=1;try{var _tp=HTMLMediaElement.prototype.play;"
        + "HTMLMediaElement.prototype.play=function(){try{if(TartilApp.isPlaying())return Promise.resolve();}catch(x){}return _tp.apply(this,arguments);};}catch(x){}}"
        + "if(!window.__tartilWaveTimer){window.__tartilWaveTimer=setInterval(function(){var el=document.getElementById('tartilMushafCard');if(!el)return;"
        + "var pl=false;try{pl=TartilApp.isPlaying();}catch(x){}"
        + "try{if(pl){var ms=document.querySelectorAll('audio,video');for(var i=0;i<ms.length;i++){if(!ms[i].paused){try{ms[i].pause();}catch(y){}}}}}catch(x){}"
        + "if(pl&&!el.classList.contains('playing'))el.classList.add('playing');"
        + "else if(!pl&&el.classList.contains('playing'))el.classList.remove('playing');},900);}"
        + "var mo=new MutationObserver(function(){if(window.__tartilBusy)return;clearTimeout(window.__tartilT);window.__tartilT=setTimeout(inject,400);});"
        + "mo.observe(document.body,{childList:true,subtree:true});"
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
