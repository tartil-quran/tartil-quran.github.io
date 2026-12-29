package com.quran.labs.androidquran.tartil;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.Menu;
import android.view.MenuItem;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import com.quran.labs.androidquran.R;
import com.quran.labs.androidquran.util.QuranFileUtils;
import com.quran.labs.androidquran.util.QuranScreenInfo;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.lang.ref.WeakReference;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Locale;

/**
 * ترتيل: تنزيل صفحات المصحف أوفلاين.
 *
 * الصفحات بتتخزن في نفس المجلد اللي التطبيق بيقرا منه (getQuranImagesDirectory)،
 * فالصفحة المتخزنة بتفتح بدون نت من غير أي تعديل في مسار القراءة نفسه.
 *
 * مفيش أي عنصر ثابت بيغطي صفحة المصحف:
 *  - لو الصفحات مش متخزنة، بيطلع حوار في نص الشاشة أول ما تاب المصحف يفتح.
 *  - وقت التنزيل، لو المستخدم قفل الحوار، بيبان شيب صغير في الركن فيه النسبة،
 *    وبيفتح الحوار لما يتلمس.
 *  - عنصر القائمة «تنزيل المصحف أوفلاين» بيعرض الحالة الحالية.
 */
public final class TartilMushafOffline {

  private static final int PAGE_COUNT = 604;
  private static final String PREFS = "tartil_offline";

  private static final int ST_UNKNOWN = -1;
  private static final int ST_NONE = 0;
  private static final int ST_PARTIAL = 1;
  private static final int ST_RUNNING = 2;
  private static final int ST_DONE = 3;

  // ألوان ثيم ترتيل
  private static final int C_GOLD = 0xFFD6B36C;
  private static final int C_GOLD_DIM = 0xFF9C7C42;
  private static final int C_INK = 0xFFF3EFE3;
  private static final int C_MUTED = 0xFF8B9C93;
  private static final int C_CARD = 0xFF13221D;
  private static final int C_DARK = 0xFF0B1512;
  private static final int C_DANGER = 0xFFE2A0A0;
  private static final int C_LINE = 0x29D6B36C;
  private static final int C_TRACK = 0x33222F2A;

  private static final Handler MAIN = new Handler(Looper.getMainLooper());

  private static WeakReference<Activity> sActivity = new WeakReference<Activity>(null);
  private static QuranFileUtils sFileUtils;
  private static QuranScreenInfo sScreenInfo;

  private static volatile boolean sRunning = false;
  private static volatile boolean sStop = false;
  private static volatile boolean sScanned = false;
  private static volatile int sHave = 0;
  private static volatile long sEst = 0L;
  private static volatile long sBytes = 0L;
  private static volatile String sNote = null;

  private static boolean sNagged = false;
  private static Thread sThread;

  private static Dialog sDialog;
  private static TextView sDTitle;
  private static TextView sDSub;
  private static TextView sDInfo;
  private static LinearLayout sDProgWrap;
  private static TextView sDProg1;
  private static TextView sDProg2;
  private static View sDFill;
  private static TextView sDPrimary;
  private static TextView sDSecondary;

  private static WeakReference<MenuItem> sMenuItem = new WeakReference<MenuItem>(null);
  private static WeakReference<TextView> sChip = new WeakReference<TextView>(null);

  private TartilMushafOffline() {
  }

  // ---------------------------------------------------------------- entry

  public static void attach(Activity activity, QuranFileUtils fileUtils, QuranScreenInfo screenInfo) {
    if (activity == null || fileUtils == null || screenInfo == null) {
      return;
    }
    sActivity = new WeakReference<Activity>(activity);
    sFileUtils = fileUtils;
    sScreenInfo = screenInfo;
    hideChip();
    scan(true);
  }

  public static void syncMenu(Menu menu) {
    if (menu == null) {
      return;
    }
    MenuItem item = menu.findItem(R.id.tartil_offline);
    if (item != null) {
      sMenuItem = new WeakReference<MenuItem>(item);
      item.setTitle(menuTitle());
    }
  }

  public static void showFromMenu(Activity activity) {
    if (activity != null) {
      sActivity = new WeakReference<Activity>(activity);
    }
    showDialog();
  }

  // ---------------------------------------------------------------- state

  private static int state() {
    if (sRunning) {
      return ST_RUNNING;
    }
    if (!sScanned) {
      return ST_UNKNOWN;
    }
    if (sHave >= PAGE_COUNT) {
      return ST_DONE;
    }
    if (sHave > 0) {
      return ST_PARTIAL;
    }
    return ST_NONE;
  }

  private static int percent() {
    int p = (sHave * 100) / PAGE_COUNT;
    if (p < 0) {
      p = 0;
    }
    if (p > 100) {
      p = 100;
    }
    return p;
  }

  // ---------------------------------------------------------------- scan

  private static void scan(final boolean promptAfter) {
    final Activity activity = sActivity.get();
    final QuranFileUtils fu = sFileUtils;
    final QuranScreenInfo si = sScreenInfo;
    if (activity == null || fu == null || si == null) {
      return;
    }
    sScanned = false;
    new Thread(new Runnable() {
      @Override
      public void run() {
        final String width = si.getWidthParam();
        final File dir = fu.getQuranImagesDirectory(width);
        final int have = countStored(dir);
        final long est = estimateBytes(activity, fu, width);
        MAIN.post(new Runnable() {
          @Override
          public void run() {
            if (!sRunning) {
              sHave = have;
            }
            sEst = est;
            sScanned = true;
            refreshUi();
            if (promptAfter && !sRunning && !sNagged && state() != ST_DONE) {
              Activity a = sActivity.get();
              if (a != null && !a.isFinishing()) {
                showDialog();
              }
            }
          }
        });
      }
    }, "tartil-offline-scan").start();
  }

  private static int countStored(File dir) {
    if (dir == null || !dir.exists()) {
      return 0;
    }
    int n = 0;
    for (int i = 1; i <= PAGE_COUNT; i++) {
      File f = new File(dir, pageName(i));
      if (f.exists() && f.length() > 0L) {
        n++;
      }
    }
    return n;
  }

  private static long estimateBytes(Context context, QuranFileUtils fu, String width) {
    if (context != null) {
      SharedPreferences sp = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
      long cached = sp.getLong("est" + width, 0L);
      if (cached > 0L) {
        return cached;
      }
    }
    long fromHead = 0L;
    HttpURLConnection c = null;
    try {
      URL url = new URL(fu.getZipFileUrl(width));
      c = (HttpURLConnection) url.openConnection();
      c.setConnectTimeout(12000);
      c.setReadTimeout(12000);
      c.setRequestMethod("HEAD");
      c.setInstanceFollowRedirects(true);
      int code = c.getResponseCode();
      if (code == 200) {
        fromHead = c.getContentLength();
      }
    } catch (Throwable ignored) {
      fromHead = 0L;
    } finally {
      if (c != null) {
        try {
          c.disconnect();
        } catch (Throwable ignored) {
        }
      }
    }
    if (fromHead > 0L) {
      if (context != null) {
        try {
          context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
              .edit().putLong("est" + width, fromHead).apply();
        } catch (Throwable ignored) {
        }
      }
      return fromHead;
    }
    return fallbackBytes(width);
  }

  private static long fallbackBytes(String width) {
    int w = 1024;
    try {
      w = Integer.parseInt(width.replace("_", "").trim());
    } catch (Throwable ignored) {
      w = 1024;
    }
    if (w <= 320) {
      return 17705069L;
    }
    if (w <= 480) {
      return 26874410L;
    }
    if (w <= 800) {
      return 48175049L;
    }
    if (w <= 1024) {
      return 63441877L;
    }
    return 81122332L;
  }

  // ---------------------------------------------------------------- download

  private static void startDownload() {
    if (sRunning) {
      return;
    }
    final Activity activity = sActivity.get();
    final QuranFileUtils fu = sFileUtils;
    final QuranScreenInfo si = sScreenInfo;
    if (activity == null || fu == null || si == null) {
      return;
    }
    final String width = si.getWidthParam();
    final File dir = fu.getQuranImagesDirectory(width);
    if (!dir.exists()) {
      dir.mkdirs();
    }
    String base = null;
    try {
      base = fu.getTartilImagesBaseUrl();
    } catch (Throwable ignored) {
      base = null;
    }
    if (base == null || base.length() == 0) {
      sNote = "مش عارفين نجيب الصفحات دلوقتي";
      refreshUi();
      return;
    }
    if (!base.endsWith("/")) {
      base = base + "/";
    }
    final String baseUrl = base;

    sRunning = true;
    sStop = false;
    sNote = null;
    sBytes = 0L;
    refreshUi();

    sThread = new Thread(new Runnable() {
      @Override
      public void run() {
        int fails = 0;
        int stored = countStored(dir);
        String note = null;
        try {
          for (int p = 1; p <= PAGE_COUNT; p++) {
            if (sStop) {
              note = null;
              break;
            }
            String name = pageName(p);
            File out = new File(dir, name);
            if (out.exists() && out.length() > 0L) {
              stored++;
              sHave = stored;
              continue;
            }
            if (fetch(baseUrl + "width" + width + "/" + name, out, dir)) {
              stored++;
              sHave = stored;
              fails = 0;
            } else {
              if (sStop) {
                note = null;
                break;
              }
              fails++;
              if (fails >= 12) {
                note = "النت واقع — جرّب تاني";
                break;
              }
            }
            if (p % 3 == 0) {
              MAIN.post(new Runnable() {
                @Override
                public void run() {
                  refreshUi();
                }
              });
            }
          }
        } catch (Throwable t) {
          note = "حصلت مشكلة — جرّب تاني";
        }
        final String doneNote = note;
        final int finalStored = countStored(dir);
        MAIN.post(new Runnable() {
          @Override
          public void run() {
            sRunning = false;
            sStop = false;
            sHave = finalStored;
            sScanned = true;
            sNote = doneNote;
            refreshUi();
          }
        });
      }
    }, "tartil-offline-download");
    sThread.start();
  }

  private static void pauseDownload() {
    if (sRunning) {
      sStop = true;
    }
  }

  private static boolean fetch(String url, File out, File dir) {
    File tmp = new File(dir, out.getName() + ".part");
    HttpURLConnection c = null;
    InputStream in = null;
    FileOutputStream fos = null;
    boolean ok = false;
    try {
      c = (HttpURLConnection) new URL(url).openConnection();
      c.setConnectTimeout(15000);
      c.setReadTimeout(30000);
      c.setInstanceFollowRedirects(true);
      c.setRequestProperty("User-Agent", "Tartil-Android");
      int code = c.getResponseCode();
      if (code != 200) {
        return false;
      }
      in = c.getInputStream();
      fos = new FileOutputStream(tmp);
      byte[] buf = new byte[16384];
      int n;
      while ((n = in.read(buf)) > 0) {
        if (sStop) {
          return false;
        }
        fos.write(buf, 0, n);
        sBytes += n;
      }
      fos.flush();
      ok = tmp.length() > 0L;
      return ok && tmp.renameTo(out);
    } catch (Throwable t) {
      return false;
    } finally {
      if (fos != null) {
        try {
          fos.close();
        } catch (Throwable ignored) {
        }
      }
      if (in != null) {
        try {
          in.close();
        } catch (Throwable ignored) {
        }
      }
      if (c != null) {
        try {
          c.disconnect();
        } catch (Throwable ignored) {
        }
      }
      if (!ok && tmp.exists()) {
        tmp.delete();
      }
    }
  }

  private static String pageName(int p) {
    return String.format(Locale.US, "page%03d.png", p);
  }

  // ---------------------------------------------------------------- delete

  private static void confirmDelete(final Activity activity) {
    if (activity == null || activity.isFinishing()) {
      return;
    }
    AlertDialog.Builder b = new AlertDialog.Builder(activity);
    b.setTitle("حذف المصحف من الجهاز؟");
    b.setMessage("هتتشال " + PAGE_COUNT + " صفحة (حوالي " + fmtMb(sEst) + ") وهتحتاج نت تاني عشان تشوف المصحف.");
    b.setPositiveButton("حذف", new DialogInterface.OnClickListener() {
      @Override
      public void onClick(DialogInterface dialog, int which) {
        deleteAll(activity);
      }
    });
    b.setNegativeButton("إلغاء", null);
    AlertDialog d = b.create();
    d.show();
  }

  private static void deleteAll(final Activity activity) {
    final QuranFileUtils fu = sFileUtils;
    final QuranScreenInfo si = sScreenInfo;
    if (fu == null || si == null) {
      return;
    }
    final File dir = fu.getQuranImagesDirectory(si.getWidthParam());
    new Thread(new Runnable() {
      @Override
      public void run() {
        for (int i = 1; i <= PAGE_COUNT; i++) {
          File f = new File(dir, pageName(i));
          if (f.exists()) {
            f.delete();
          }
          File part = new File(dir, pageName(i) + ".part");
          if (part.exists()) {
            part.delete();
          }
        }
        final int left = countStored(dir);
        MAIN.post(new Runnable() {
          @Override
          public void run() {
            sHave = left;
            sScanned = true;
            sNote = null;
            refreshUi();
          }
        });
      }
    }, "tartil-offline-delete").start();
  }

  // ---------------------------------------------------------------- ui

  private static void refreshUi() {
    updateMenuTitle();
    updateChip();
    updateDialog();
  }

  private static String menuTitle() {
    int st = state();
    if (st == ST_RUNNING) {
      return "المصحف بينزل " + percent() + "٪";
    }
    if (st == ST_DONE) {
      return "المصحف متخزن · " + fmtMb(sEst) + " · حذف";
    }
    if (st == ST_PARTIAL) {
      return "تنزيل المصحف أوفلاين (" + sHave + " من " + PAGE_COUNT + ")";
    }
    return "تنزيل المصحف أوفلاين";
  }

  private static void updateMenuTitle() {
    MenuItem item = sMenuItem.get();
    if (item != null) {
      item.setTitle(menuTitle());
    }
  }

  private static void updateChip() {
    TextView chip = sChip.get();
    if (state() == ST_RUNNING && sDialog == null) {
      if (chip == null) {
        chip = addChip();
      }
      if (chip != null) {
        chip.setText(percent() + "٪");
        chip.setVisibility(View.VISIBLE);
      }
    } else if (chip != null) {
      chip.setVisibility(View.GONE);
    }
  }

  private static void hideChip() {
    TextView chip = sChip.get();
    if (chip != null) {
      chip.setVisibility(View.GONE);
    }
  }

  private static TextView addChip() {
    Activity activity = sActivity.get();
    if (activity == null || activity.isFinishing()) {
      return null;
    }
    View pager = activity.findViewById(R.id.quran_pager);
    if (pager == null || pager.getParent() == null) {
      return null;
    }
    ViewGroup parent = (ViewGroup) pager.getParent();
    if (!(parent instanceof FrameLayout)) {
      return null;
    }
    TextView chip = new TextView(activity);
    chip.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11f);
    chip.setTextColor(C_GOLD);
    chip.setTypeface(Typeface.DEFAULT_BOLD);
    chip.setGravity(Gravity.CENTER);
    chip.setPadding((int) dp(activity, 8), (int) dp(activity, 3),
        (int) dp(activity, 8), (int) dp(activity, 3));
    GradientDrawable bg = new GradientDrawable();
    bg.setColor(0xE60B1512);
    bg.setCornerRadius(dp(activity, 13));
    bg.setStroke(Math.max(1, (int) dp(activity, 1)), 0x66D6B36C);
    chip.setBackground(bg);
    chip.setText("0٪");
    chip.setOnClickListener(new View.OnClickListener() {
      @Override
      public void onClick(View v) {
        showDialog();
      }
    });
    FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
        FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT);
    lp.gravity = Gravity.TOP | Gravity.END;
    lp.topMargin = (int) dp(activity, 60);
    lp.setMarginEnd((int) dp(activity, 8));
    parent.addView(chip, lp);
    sChip = new WeakReference<TextView>(chip);
    final View toolbar = activity.findViewById(R.id.toolbar_area);
    final View chipView = chip;
    chip.post(new Runnable() {
      @Override
      public void run() {
        if (toolbar == null || toolbar.getBottom() <= 0) {
          return;
        }
        ViewGroup.LayoutParams vp = chipView.getLayoutParams();
        if (vp instanceof FrameLayout.LayoutParams) {
          FrameLayout.LayoutParams flp = (FrameLayout.LayoutParams) vp;
          flp.topMargin = toolbar.getBottom() + (int) dp(chipView.getContext(), 6);
          chipView.setLayoutParams(flp);
        }
      }
    });
    return chip;
  }

  private static void showDialog() {
    final Activity activity = sActivity.get();
    if (activity == null || activity.isFinishing()) {
      return;
    }
    if (sDialog != null) {
      updateDialog();
      return;
    }
    Dialog d = new Dialog(activity);
    d.requestWindowFeature(Window.FEATURE_NO_TITLE);

    LinearLayout card = new LinearLayout(activity);
    card.setOrientation(LinearLayout.VERTICAL);
    card.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
    GradientDrawable bg = new GradientDrawable();
    bg.setColor(C_CARD);
    bg.setCornerRadius(dp(activity, 20));
    bg.setStroke(Math.max(1, (int) dp(activity, 1)), C_LINE);
    card.setBackground(bg);
    int pad = (int) dp(activity, 18);
    card.setPadding(pad, pad, pad, (int) dp(activity, 14));

    sDTitle = new TextView(activity);
    sDTitle.setTextColor(C_INK);
    sDTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18f);
    sDTitle.setTypeface(Typeface.DEFAULT_BOLD);
    card.addView(sDTitle);

    sDSub = new TextView(activity);
    sDSub.setTextColor(C_MUTED);
    sDSub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f);
    sDSub.setLineSpacing(dp(activity, 4), 1f);
    LinearLayout.LayoutParams subLp = new LinearLayout.LayoutParams(
        LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
    subLp.topMargin = (int) dp(activity, 8);
    card.addView(sDSub, subLp);

    sDInfo = new TextView(activity);
    sDInfo.setTextColor(C_GOLD);
    sDInfo.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12.5f);
    LinearLayout.LayoutParams infoLp = new LinearLayout.LayoutParams(
        LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
    infoLp.topMargin = (int) dp(activity, 10);
    card.addView(sDInfo, infoLp);

    sDProgWrap = new LinearLayout(activity);
    sDProgWrap.setOrientation(LinearLayout.VERTICAL);
    LinearLayout.LayoutParams wrapLp = new LinearLayout.LayoutParams(
        LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
    wrapLp.topMargin = (int) dp(activity, 14);
    card.addView(sDProgWrap, wrapLp);

    sDProg1 = new TextView(activity);
    sDProg1.setTextColor(C_INK);
    sDProg1.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f);
    sDProgWrap.addView(sDProg1);

    LinearLayout track = new LinearLayout(activity);
    track.setOrientation(LinearLayout.HORIZONTAL);
    GradientDrawable tbg = new GradientDrawable();
    tbg.setColor(C_TRACK);
    tbg.setCornerRadius(dp(activity, 4));
    track.setBackground(tbg);
    LinearLayout.LayoutParams trackLp = new LinearLayout.LayoutParams(
        LinearLayout.LayoutParams.MATCH_PARENT, (int) dp(activity, 7));
    trackLp.topMargin = (int) dp(activity, 8);
    trackLp.bottomMargin = (int) dp(activity, 8);
    sDProgWrap.addView(track, trackLp);

    sDFill = new View(activity);
    GradientDrawable fbg = new GradientDrawable();
    fbg.setColor(C_GOLD);
    fbg.setCornerRadius(dp(activity, 4));
    sDFill.setBackground(fbg);
    track.addView(sDFill, new LinearLayout.LayoutParams(0,
        LinearLayout.LayoutParams.MATCH_PARENT, 0.01f));
    View spacer = new View(activity);
    track.addView(spacer, new LinearLayout.LayoutParams(0,
        LinearLayout.LayoutParams.MATCH_PARENT, 0.99f));

    sDProg2 = new TextView(activity);
    sDProg2.setTextColor(C_GOLD_DIM);
    sDProg2.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12f);
    sDProgWrap.addView(sDProg2);

    LinearLayout buttons = new LinearLayout(activity);
    buttons.setOrientation(LinearLayout.HORIZONTAL);
    buttons.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
    LinearLayout.LayoutParams btnRowLp = new LinearLayout.LayoutParams(
        LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
    btnRowLp.topMargin = (int) dp(activity, 18);
    card.addView(buttons, btnRowLp);

    sDPrimary = new TextView(activity);
    sDPrimary.setGravity(Gravity.CENTER);
    sDPrimary.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f);
    sDPrimary.setTypeface(Typeface.DEFAULT_BOLD);
    sDPrimary.setTextColor(C_DARK);
    sDPrimary.setMinHeight((int) dp(activity, 46));
    GradientDrawable pbg = new GradientDrawable();
    pbg.setColor(C_GOLD);
    pbg.setCornerRadius(dp(activity, 15));
    sDPrimary.setBackground(pbg);
    sDPrimary.setOnClickListener(new View.OnClickListener() {
      @Override
      public void onClick(View v) {
        int st = state();
        if (st == ST_RUNNING) {
          pauseDownload();
        } else if (st == ST_DONE) {
          closeDialog();
        } else {
          startDownload();
        }
      }
    });
    LinearLayout.LayoutParams plp = new LinearLayout.LayoutParams(0,
        (int) dp(activity, 46), 1f);
    buttons.addView(sDPrimary, plp);

    sDSecondary = new TextView(activity);
    sDSecondary.setGravity(Gravity.CENTER);
    sDSecondary.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14f);
    sDSecondary.setMinHeight((int) dp(activity, 46));
    sDSecondary.setOnClickListener(new View.OnClickListener() {
      @Override
      public void onClick(View v) {
        int st = state();
        if (st == ST_DONE) {
          Activity a = sActivity.get();
          closeDialog();
          confirmDelete(a);
        } else {
          sNagged = true;
          closeDialog();
        }
      }
    });
    LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(0,
        (int) dp(activity, 46), 1f);
    slp.setMarginStart((int) dp(activity, 10));
    buttons.addView(sDSecondary, slp);

    d.setContentView(card);
    d.setCanceledOnTouchOutside(true);
    d.setOnDismissListener(new DialogInterface.OnDismissListener() {
      @Override
      public void onDismiss(DialogInterface dialog) {
        int st = state();
        sDialog = null;
        sDTitle = null;
        sDSub = null;
        sDInfo = null;
        sDProgWrap = null;
        sDProg1 = null;
        sDProg2 = null;
        sDFill = null;
        sDPrimary = null;
        sDSecondary = null;
        if (st != ST_RUNNING && st != ST_DONE) {
          sNagged = true;
        }
        updateChip();
      }
    });
    d.show();
    Window win = d.getWindow();
    if (win != null) {
      win.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
      win.addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
      WindowManager.LayoutParams lp = win.getAttributes();
      lp.dimAmount = 0.62f;
      int max = (int) dp(activity, 360);
      int screen = activity.getResources().getDisplayMetrics().widthPixels;
      lp.width = Math.min(max, (int) (screen * 0.9f));
      lp.height = WindowManager.LayoutParams.WRAP_CONTENT;
      win.setAttributes(lp);
    }
    sDialog = d;
    updateDialog();
    updateChip();
  }

  private static void closeDialog() {
    Dialog d = sDialog;
    sDialog = null;
    if (d != null) {
      try {
        d.dismiss();
      } catch (Throwable ignored) {
      }
    }
    updateChip();
  }

  private static void updateDialog() {
    Activity activity = sActivity.get();
    if (sDialog == null || sDTitle == null || activity == null) {
      return;
    }
    int st = state();
    String est = fmtMb(sEst);
    if (st == ST_RUNNING) {
      sDTitle.setText("بينزل المصحف");
      sDSub.setText("سيب التطبيق مفتوح لحد ما يخلص. لو قفلت الحوار التنزيل بيكمّل، وتقدر توقفه وترجع تكمّل بعدين.");
      sDInfo.setVisibility(View.GONE);
      sDProgWrap.setVisibility(View.VISIBLE);
      sDProg1.setText("\u200F" + percent() + "٪ · " + sHave + " من " + PAGE_COUNT + " صفحة");
      sDProg2.setText("\u200F" + fmtMb(sBytes) + " من حوالي " + est);
      setFill(percent());
      stylePrimary("إيقاف", C_GOLD, C_DARK);
      styleSecondary("إخفاء", C_INK, C_LINE);
      return;
    }
    sDProgWrap.setVisibility(View.GONE);
    sDInfo.setVisibility(View.VISIBLE);
    if (st == ST_DONE) {
      sDTitle.setText("المصحف متخزن");
      sDSub.setText("كل الصفحات على الجهاز — المصحف هيفتح على طول بدون نت.");
      sDInfo.setText("\u200F" + PAGE_COUNT + " صفحة · " + est);
      stylePrimary("تم", C_GOLD, C_DARK);
      styleSecondary("حذف", C_DANGER, 0x55E2A0A0);
    } else if (st == ST_PARTIAL) {
      sDTitle.setText("نزّل المصحف");
      sDSub.setText("نزّل باقي الصفحات عشان المصحف يفتح على طول بدون نت.");
      sDInfo.setText("\u200Fمتخزن " + sHave + " من " + PAGE_COUNT + " صفحة · حوالي " + est);
      stylePrimary("كمّل التنزيل", C_GOLD, C_DARK);
      styleSecondary("بعدين", C_INK, C_LINE);
    } else {
      sDTitle.setText("نزّل المصحف");
      sDSub.setText("نزّل المصحف عشان يفتح على طول بدون نت.");
      sDInfo.setText("\u200F" + PAGE_COUNT + " صفحة · حوالي " + est);
      stylePrimary("تنزيل", C_GOLD, C_DARK);
      styleSecondary("بعدين", C_INK, C_LINE);
    }
    if (sNote != null) {
      sDInfo.setText(sDInfo.getText() + " · " + sNote);
    }
  }

  private static void setFill(int pct) {
    if (sDFill == null) {
      return;
    }
    ViewGroup parent = (ViewGroup) sDFill.getParent();
    if (parent == null || parent.getChildCount() < 2) {
      return;
    }
    float f = pct / 100f;
    if (f < 0.01f) {
      f = 0.01f;
    }
    if (f > 1f) {
      f = 1f;
    }
    LinearLayout.LayoutParams flp = (LinearLayout.LayoutParams) sDFill.getLayoutParams();
    flp.weight = f;
    sDFill.setLayoutParams(flp);
    View spacer = parent.getChildAt(1);
    LinearLayout.LayoutParams slp = (LinearLayout.LayoutParams) spacer.getLayoutParams();
    slp.weight = 1f - f;
    spacer.setLayoutParams(slp);
  }

  private static void stylePrimary(String text, int bgColor, int textColor) {
    if (sDPrimary == null) {
      return;
    }
    sDPrimary.setText(text);
    sDPrimary.setTextColor(textColor);
    GradientDrawable bg = new GradientDrawable();
    bg.setColor(bgColor);
    bg.setCornerRadius(dp(sDPrimary.getContext(), 15));
    sDPrimary.setBackground(bg);
  }

  private static void styleSecondary(String text, int textColor, int strokeColor) {
    if (sDSecondary == null) {
      return;
    }
    sDSecondary.setText(text);
    sDSecondary.setTextColor(textColor);
    GradientDrawable bg = new GradientDrawable();
    bg.setColor(Color.TRANSPARENT);
    bg.setCornerRadius(dp(sDSecondary.getContext(), 15));
    bg.setStroke(Math.max(1, (int) dp(sDSecondary.getContext(), 1)), strokeColor);
    sDSecondary.setBackground(bg);
  }

  // ---------------------------------------------------------------- helpers

  private static String fmtMb(long bytes) {
    if (bytes <= 0L) {
      return "63 ميجا";
    }
    double mb = bytes / 1048576.0;
    if (mb >= 1000.0) {
      return String.format(Locale.US, "%.1f جيجا", mb / 1024.0);
    }
    if (mb >= 10.0) {
      return String.format(Locale.US, "%.0f ميجا", mb);
    }
    return String.format(Locale.US, "%.1f ميجا", mb);
  }

  private static float dp(Context c, float v) {
    return TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v,
        c.getResources().getDisplayMetrics());
  }
}
