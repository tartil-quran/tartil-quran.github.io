/* ترتيل — خدمة تشغيل الصوت في الخلفية كما في الإصدار 1.3.5. */
package com.tartilquran.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.media.AudioManager;
import android.media.MediaMetadata;
import android.media.session.MediaSession;
import android.media.session.PlaybackState;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.SystemClock;
import org.json.JSONObject;


public class PlaybackService extends Service {
    public static final String ACTION_CMD = "com.tartilquran.app.CMD";
    public static final String ACTION_ENSURE = "com.tartilquran.app.ENSURE";
    public static final String ACTION_IDLE = "com.tartilquran.app.IDLE";
    public static final String ACTION_STOP = "com.tartilquran.app.STOP";
    private static final String CH = "tartil_playback";
    private static final int ID = 4171;
    private static PlaybackService live;
    private AudioManager am;
    private PowerManager.WakeLock lock;
    private MediaSession session;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private String title = "ترتيل";
    private String sub = "";
    private boolean playing = false;
    private boolean downloading = false;
    private boolean fg = false;
    private long posMs = 0;
    private long durMs = 0;
    private float speed = 1.0f;
    private boolean resumeWanted = false;
    private int quietHits = 0;
    private long watchStart = 0;
    private final Runnable idleStop = new Runnable() { 
        @Override
        public void run() {
            if (PlaybackService.this.playing || PlaybackService.this.downloading || PlaybackService.this.resumeWanted) {
                return;
            }
            PlaybackService.this.stopSelf();
        }
    };
    private final Runnable watcher = new Runnable() { 
        @Override
        public void run() {
            if (PlaybackService.this.resumeWanted) {
                if (PlaybackService.this.playing) {
                    PlaybackService.this.resumeWanted = false;
                    return;
                }
                if (SystemClock.elapsedRealtime() - PlaybackService.this.watchStart > 3600000) {
                    PlaybackService.this.resumeWanted = false;
                    return;
                }
                if (PlaybackService.this.otherAudioPlaying()) {
                    PlaybackService.this.quietHits = 0;
                } else {
                    PlaybackService.this.quietHits++;
                    if (PlaybackService.this.quietHits >= 2) {
                        PlaybackService.this.resumeWanted = false;
                        PlaybackService.this.quietHits = 0;
                        MainActivity.exec("window.TartilNative&&window.TartilNative.cmd('play')");
                        return;
                    }
                }
                PlaybackService.this.ui.postDelayed(this, 2500L);
            }
        }
    };

    @Override // android.app.Service
    public IBinder onBind(Intent intent) {
        return null;
    }

    public static boolean isLive() {
        return live != null;
    }

    public static void onExternalPause() {
        PlaybackService playbackService = live;
        if (playbackService == null) {
            return;
        }
        playbackService.ui.post(new Runnable() { 
            @Override
            public void run() {
                playbackService.watchResume();
            }
        });
    }

    public static void onUserPause() {
        PlaybackService playbackService = live;
        if (playbackService == null) {
            return;
        }
        playbackService.ui.post(new Runnable() { 
            @Override
            public void run() {
                playbackService.resumeWanted = false;
                playbackService.quietHits = 0;
                playbackService.ui.removeCallbacks(playbackService.watcher);
                playbackService.refresh();
            }
        });
    }

    
    public void watchResume() {
        this.resumeWanted = true;
        this.quietHits = 0;
        this.watchStart = SystemClock.elapsedRealtime();
        this.ui.removeCallbacks(this.idleStop);
        this.ui.removeCallbacks(this.watcher);
        this.ui.postDelayed(this.watcher, 2000L);
        refresh();
    }

    
    public boolean otherAudioPlaying() {
        try {
            AudioManager audioManager = this.am;
            if (audioManager == null) {
                return false;
            }
            if (audioManager.getMode() != 0) {
                return true;
            }
            return this.am.isMusicActive();
        } catch (Exception unused) {
            return false;
        }
    }

    public static void pushState(Context context, final String str) {
        PlaybackService playbackService = live;
        if (playbackService == null) {
            return;
        }
        playbackService.ui.post(new Runnable() { 
            @Override
            public void run() {
                playbackService.apply(str);
            }
        });
    }

    @Override // android.app.Service
    public void onCreate() {
        super.onCreate();
        live = this;
        createChannel();
        MediaSession mediaSession = new MediaSession(this, "Tartil");
        this.session = mediaSession;
        mediaSession.setFlags(3);
        this.session.setCallback(new MediaSession.Callback() { 
            @Override // android.media.session.MediaSession.Callback
            public void onPlay() {
                PlaybackService.this.send("play");
            }

            @Override // android.media.session.MediaSession.Callback
            public void onPause() {
                PlaybackService.this.send("pause");
            }

            @Override // android.media.session.MediaSession.Callback
            public void onStop() {
                PlaybackService.this.send("pause");
            }

            @Override // android.media.session.MediaSession.Callback
            public void onSkipToNext() {
                PlaybackService.this.send("next");
            }

            @Override // android.media.session.MediaSession.Callback
            public void onSkipToPrevious() {
                PlaybackService.this.send("prev");
            }

            @Override // android.media.session.MediaSession.Callback
            public void onSeekTo(long j) {
                MainActivity.exec("window.TartilNative&&window.TartilNative.seek(" + j + ")");
            }
        });
        this.session.setActive(true);
        this.am = (AudioManager) getSystemService("audio");
        PowerManager powerManager = (PowerManager) getSystemService("power");
        if (powerManager != null) {
            PowerManager.WakeLock wakeLockNewWakeLock = powerManager.newWakeLock(1, "tartil:playback");
            this.lock = wakeLockNewWakeLock;
            wakeLockNewWakeLock.setReferenceCounted(false);
        }
    }

    @Override // android.app.Service
    public int onStartCommand(Intent intent, int i, int i2) {
        if (intent == null) {
            return 2;
        }
        String action = intent.getAction();
        if (ACTION_ENSURE.equals(action)) {
            this.playing = intent.getBooleanExtra("playing", this.playing);
            this.downloading = intent.getBooleanExtra("downloading", this.downloading);
            if (!this.fg) {
                Notification notificationBuild = build();
                if (Build.VERSION.SDK_INT >= 29) {
                    startForeground(ID, notificationBuild, fgType());
                } else {
                    startForeground(ID, notificationBuild);
                }
                this.fg = true;
            }
            refresh();
            return 1;
        }
        if (ACTION_IDLE.equals(action)) {
            this.playing = false;
            this.downloading = false;
            refresh();
            return 2;
        }
        if (ACTION_CMD.equals(action)) {
            send(intent.getStringExtra("cmd"));
            return 2;
        }
        if (ACTION_STOP.equals(action)) {
            stopSelf();
        }
        return 2;
    }

    
    public void apply(String str) {
        try {
            JSONObject jSONObject = new JSONObject(str);
            this.title = jSONObject.optString("title", this.title);
            this.sub = jSONObject.optString("sub", this.sub);
            this.playing = jSONObject.optBoolean("playing", this.playing);
            this.posMs = jSONObject.optLong("pos", this.posMs);
            this.durMs = jSONObject.optLong("dur", this.durMs);
            this.speed = (float) jSONObject.optDouble("speed", this.speed);
        } catch (Exception unused) {
        }
        if (this.playing) {
            this.resumeWanted = false;
            this.quietHits = 0;
            this.ui.removeCallbacks(this.watcher);
        }
        refresh();
    }

    
    public void refresh() {
        try {
            this.session.setMetadata(new MediaMetadata.Builder().putString("android.media.metadata.TITLE", this.title).putString("android.media.metadata.ARTIST", this.sub).putLong("android.media.metadata.DURATION", Math.max(0L, this.durMs)).build());
            this.session.setPlaybackState(new PlaybackState.Builder().setActions(823L).setState(this.playing ? 3 : 2, this.posMs, this.playing ? Math.max(0.1f, this.speed) : 0.0f).build());
        } catch (Exception unused) {
        }
        if (this.playing || this.downloading || this.resumeWanted) {
            this.ui.removeCallbacks(this.idleStop);
            PowerManager.WakeLock wakeLock = this.lock;
            if (wakeLock != null && !wakeLock.isHeld()) {
                try {
                    this.lock.acquire();
                } catch (Exception unused2) {
                }
            }
            Notification notificationBuild = build();
            if (!this.fg) {
                if (Build.VERSION.SDK_INT >= 29) {
                    startForeground(ID, notificationBuild, fgType());
                } else {
                    startForeground(ID, notificationBuild);
                }
                this.fg = true;
                return;
            }
            try {
                NotificationManager notificationManager = (NotificationManager) getSystemService("notification");
                if (notificationManager != null) {
                    notificationManager.notify(ID, notificationBuild);
                    return;
                }
                return;
            } catch (Exception unused3) {
                return;
            }
        }
        if (this.fg) {
            stopForeground(2);
            this.fg = false;
        }
        PowerManager.WakeLock wakeLock2 = this.lock;
        if (wakeLock2 != null && wakeLock2.isHeld()) {
            try {
                this.lock.release();
            } catch (Exception unused4) {
            }
        }
        this.ui.removeCallbacks(this.idleStop);
        this.ui.postDelayed(this.idleStop, 600000L);
    }

    private int fgType() {
        return this.downloading ? 3 : 2;
    }

    private Notification build() {
        Notification.Builder builder = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, CH) : new Notification.Builder(this);
        int i = android.R.drawable.ic_media_play;
        builder.setSmallIcon(android.R.drawable.ic_media_play);
        builder.setContentTitle(this.title);
        builder.setContentText(this.sub.isEmpty() ? "ترتيل" : this.sub);
        builder.setContentIntent(openPI());
        builder.setVisibility(1);
        builder.setOnlyAlertOnce(true);
        builder.setShowWhen(false);
        builder.setOngoing(this.playing || this.downloading || this.resumeWanted);
        builder.addAction(action(android.R.drawable.ic_media_previous, "السابق", "prev"));
        boolean z = this.playing;
        if (z) {
            i = android.R.drawable.ic_media_pause;
        }
        builder.addAction(action(i, z ? "إيقاف مؤقت" : "تشغيل", "toggle"));
        builder.addAction(action(android.R.drawable.ic_media_next, "التالي", "next"));
        builder.setStyle(new Notification.MediaStyle().setMediaSession(this.session.getSessionToken()).setShowActionsInCompactView(0, 1, 2));
        return builder.build();
    }

    private Notification.Action action(int i, String str, String str2) {
        return new Notification.Action.Builder(i, str, cmdPI(str2)).build();
    }

    private PendingIntent cmdPI(String str) {
        Intent intent = new Intent(this, (Class<?>) PlaybackService.class);
        intent.setAction(ACTION_CMD);
        intent.putExtra("cmd", str);
        return PendingIntent.getService(this, Math.abs(str.hashCode() % 10000), intent, 201326592);
    }

    private PendingIntent openPI() {
        Intent intent = new Intent(this, (Class<?>) MainActivity.class);
        intent.setFlags(805306368);
        return PendingIntent.getActivity(this, 101, intent, 201326592);
    }

    
    public void send(String str) {
        if (str == null) {
            return;
        }
        MainActivity.exec("window.TartilNative&&window.TartilNative.cmd('" + str + "')");
    }

    private void createChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            try {
                NotificationChannel notificationChannel = new NotificationChannel(CH, "تشغيل التلاوات", 2);
                notificationChannel.setDescription("كنترول التشغيل والتنزيل والتطبيق في الخلفية");
                notificationChannel.setShowBadge(false);
                notificationChannel.setSound(null, null);
                NotificationManager notificationManager = (NotificationManager) getSystemService("notification");
                if (notificationManager != null) {
                    notificationManager.createNotificationChannel(notificationChannel);
                }
            } catch (Exception unused) {
            }
        }
    }

    @Override // android.app.Service
    public void onDestroy() {
        this.ui.removeCallbacks(this.idleStop);
        this.ui.removeCallbacks(this.watcher);
        MediaSession mediaSession = this.session;
        if (mediaSession != null) {
            try {
                mediaSession.setActive(false);
                this.session.release();
            } catch (Exception unused) {
            }
        }
        PowerManager.WakeLock wakeLock = this.lock;
        if (wakeLock != null && wakeLock.isHeld()) {
            try {
                this.lock.release();
            } catch (Exception unused2) {
            }
        }
        if (live == this) {
            live = null;
        }
        super.onDestroy();
    }
}
