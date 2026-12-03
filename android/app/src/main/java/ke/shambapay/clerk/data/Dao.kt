package ke.shambapay.clerk.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface FarmerDao {
    @Upsert
    suspend fun upsert(farmers: List<FarmerEntity>)

    @Query(
        "SELECT * FROM farmers WHERE farmerCode LIKE '%' || :q || '%' OR phone LIKE '%' || :q || '%' " +
            "OR fullName LIKE '%' || :q || '%' ORDER BY farmerCode LIMIT 20"
    )
    suspend fun search(q: String): List<FarmerEntity>

    @Query("SELECT COUNT(*) FROM farmers")
    fun count(): Flow<Int>
}

@Dao
interface PriceDao {
    @Query("DELETE FROM prices")
    suspend fun clear()

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(prices: List<PriceEntity>)

    @Query("SELECT * FROM prices ORDER BY crop, variety, grade")
    fun all(): Flow<List<PriceEntity>>
}

@Dao
interface DeliveryDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(delivery: DeliveryEntity)

    @Query("SELECT * FROM deliveries ORDER BY createdAtMillis DESC LIMIT 200")
    fun recent(): Flow<List<DeliveryEntity>>

    /** Rows still to upload. A row the server rejected is retried at most 5 times. */
    @Query("SELECT * FROM deliveries WHERE state != 'SYNCED' AND attempts < 5 ORDER BY createdAtMillis LIMIT :limit")
    suspend fun unsynced(limit: Int): List<DeliveryEntity>

    @Query("SELECT COUNT(*) FROM deliveries WHERE state != 'SYNCED'")
    fun unsyncedCount(): Flow<Int>

    @Query(
        "UPDATE deliveries SET state = 'SYNCED', receiptNo = :receiptNo, netKg = :netKg, amount = :amount, " +
            "error = NULL, attempts = attempts + 1 WHERE clientUuid = :clientUuid"
    )
    suspend fun markSynced(clientUuid: String, receiptNo: String, netKg: String, amount: String)

    @Query("UPDATE deliveries SET state = 'ERROR', error = :error, attempts = attempts + 1 WHERE clientUuid = :clientUuid")
    suspend fun markError(clientUuid: String, error: String)
}
