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
    val farmersAfterId: Long?,
    /** "clerk" or "owner"; null for sessions saved before the role was stored. */
    val role: String? = null,
    /** The collection point this phone records for. A clerk's comes from their account; an owner picks one. */
    val collectionPointId: Long? = null,
)

/** Tokens and settings kept in DataStore (app-private storage). */
class Session(private val context: Context) {
    private object K {
        val API = stringPreferencesKey("api_url")
        val ACCESS = stringPreferencesKey("access")
        val REFRESH = stringPreferencesKey("refresh")
        val NAME = stringPreferencesKey("name")
        val POINT = stringPreferencesKey("point")
        val POINT_ID = stringPreferencesKey("point_id")
        val ROLE = stringPreferencesKey("role")
        val FARMERS_AT = stringPreferencesKey("farmers_synced_at")
        val FARMERS_AFTER = stringPreferencesKey("farmers_after_id")
    }

    val flow: Flow<SessionInfo> = context.dataStore.data.map {
        SessionInfo(
            apiUrl = it[K.API] ?: BuildConfig.DEFAULT_API_URL,
            access = it[K.ACCESS],
            refresh = it[K.REFRESH],
            userName = it[K.NAME],
            collectionPoint = it[K.POINT],
            farmersSyncedAt = it[K.FARMERS_AT],
            farmersAfterId = it[K.FARMERS_AFTER]?.toLongOrNull(),
            role = it[K.ROLE],
            collectionPointId = it[K.POINT_ID]?.toLongOrNull(),
        )
    }

    suspend fun current(): SessionInfo = flow.first()

    suspend fun signIn(apiUrl: String, access: String, refresh: String, name: String, role: String, pointId: Long?, point: String?) {
        context.dataStore.edit {
            it[K.API] = apiUrl
            it[K.ACCESS] = access
            it[K.REFRESH] = refresh
            it[K.NAME] = name
            it[K.ROLE] = role
            if (point != null) it[K.POINT] = point else it.remove(K.POINT)
            if (pointId != null) it[K.POINT_ID] = pointId.toString() else it.remove(K.POINT_ID)
            it.remove(K.FARMERS_AT)
            it.remove(K.FARMERS_AFTER)
        }
    }

    suspend fun setCollectionPoint(id: Long, name: String) {
        context.dataStore.edit {
            it[K.POINT_ID] = id.toString()
            it[K.POINT] = name
        }
    }

    suspend fun updateTokens(access: String, refresh: String?) {
        context.dataStore.edit {
            it[K.ACCESS] = access
            if (refresh != null) it[K.REFRESH] = refresh
        }
    }

    /** Cursor for the next incremental farmer download: server time plus the last id on that page. */
    suspend fun setFarmersSyncedAt(value: String, afterId: Long?) {
        context.dataStore.edit {
            it[K.FARMERS_AT] = value
            if (afterId != null) it[K.FARMERS_AFTER] = afterId.toString() else it.remove(K.FARMERS_AFTER)
        }
    }

    suspend fun signOut() {
        context.dataStore.edit {
            it.remove(K.ACCESS)
            it.remove(K.REFRESH)
            it.remove(K.NAME)
            it.remove(K.POINT)
            it.remove(K.POINT_ID)
            it.remove(K.ROLE)
            it.remove(K.FARMERS_AT)
            it.remove(K.FARMERS_AFTER)
        }
    }
}
