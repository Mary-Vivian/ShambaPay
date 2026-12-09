package ke.shambapay.clerk

import android.app.Application
import io.sentry.android.core.SentryAndroid
import ke.shambapay.clerk.data.AppDatabase
import ke.shambapay.clerk.data.Repository
import ke.shambapay.clerk.data.Session
import ke.shambapay.clerk.sync.SyncWorker

class ShambaPayApp : Application() {
    lateinit var repository: Repository
        private set

    override fun onCreate() {
        super.onCreate()
        if (BuildConfig.SENTRY_DSN.isNotEmpty()) {
            SentryAndroid.init(this) { options ->
                options.dsn = BuildConfig.SENTRY_DSN
                options.environment = if (BuildConfig.DEBUG) "debug" else "production"
                options.release = "ke.shambapay.clerk@${BuildConfig.VERSION_NAME}+${BuildConfig.VERSION_CODE}"
                // Farmer names and phone numbers must not leave the phone in crash reports.
                options.isSendDefaultPii = false
            }
        }
        repository = Repository(AppDatabase.build(this), Session(this))
        SyncWorker.schedulePeriodic(this)
    }
}
