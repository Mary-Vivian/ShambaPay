package ke.shambapay.clerk

import android.app.Application
import ke.shambapay.clerk.data.AppDatabase
import ke.shambapay.clerk.data.Repository
import ke.shambapay.clerk.data.Session
import ke.shambapay.clerk.sync.SyncWorker

class ShambaPayApp : Application() {
    lateinit var repository: Repository
        private set

    override fun onCreate() {
        super.onCreate()
        repository = Repository(AppDatabase.build(this), Session(this))
        SyncWorker.schedulePeriodic(this)
    }
}
