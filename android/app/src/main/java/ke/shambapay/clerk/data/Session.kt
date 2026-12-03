package ke.shambapay.clerk.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import ke.shambapay.clerk.BuildConfig

private val Context.dataStore by preferencesDataStore(name = "session")

data class SessionInfo(
    val apiUrl: String,
    val access: String?,
    val refresh: String?,
    val userName: String?,
    val collectionPoint: String?,
    val farmersSyncedAt: String?,
)

/** Tokens and settings kept in DataStore (app-private storage). */
class Session(private val context: Context) {
    private object K {
        val API = stringPreferencesKey("api_url")
        val ACCESS = stringPreferencesKey("access")
        val REFRESH = stringPreferencesKey("refresh")
        val NAME = stringPreferencesKey("name")
        val POINT = stringPreferencesKey("point")
        val FARMERS_AT = stringPreferencesKey("farmers_synced_at")
    }

    val flow: Flow<SessionInfo> = context.dataStore.data.map {
        SessionInfo(
            apiUrl = it[K.API] ?: BuildConfig.DEFAULT_API_URL,
            access = it[K.ACCESS],
            refresh = it[K.REFRESH],
            userName = it[K.NAME],
            collectionPoint = it[K.POINT],
            farmersSyncedAt = it[K.FARMERS_AT],
        )
    }

    suspend fun current(): SessionInfo = flow.first()

    suspend fun signIn(apiUrl: String, access: String, refresh: String, name: String, point: String?) {
        context.dataStore.edit {
            it[K.API] = apiUrl
            it[K.ACCESS] = access
            it[K.REFRESH] = refresh
            it[K.NAME] = name
            if (point != null) it[K.POINT] = point else it.remove(K.POINT)
            it.remove(K.FARMERS_AT)
        }
    }

    suspend fun updateTokens(access: String, refresh: String?) {
        context.dataStore.edit {
            it[K.ACCESS] = access
            if (refresh != null) it[K.REFRESH] = refresh
        }
    }

    suspend fun setFarmersSyncedAt(value: String) {
        context.dataStore.edit { it[K.FARMERS_AT] = value }
    }

    suspend fun signOut() {
        context.dataStore.edit {
            it.remove(K.ACCESS)
            it.remove(K.REFRESH)
            it.remove(K.NAME)
            it.remove(K.POINT)
            it.remove(K.FARMERS_AT)
        }
    }
}
