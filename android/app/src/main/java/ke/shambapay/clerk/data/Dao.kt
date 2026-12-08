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

    @Query("SELECT * FROM farmers ORDER BY fullName COLLATE NOCASE LIMIT 500")
    fun list(): Flow<List<FarmerEntity>>

    @Query("DELETE FROM farmers WHERE id IN (:ids)")
    suspend fun deleteByIds(ids: List<Long>)

    @Query("DELETE FROM farmers WHERE clientUuid = :clientUuid")
    suspend fun deleteLocal(clientUuid: String)

    /** Clears the downloaded cache but keeps farmers registered here and not yet uploaded. */
    @Query("DELETE FROM farmers WHERE clientUuid IS NULL")
    suspend fun clearDownloaded()

    @Query("SELECT * FROM farmers WHERE phone = :phone LIMIT 1")
    suspend fun byPhone(phone: String): FarmerEntity?

    @Query("SELECT * FROM farmers WHERE (:code != '' AND farmerCode = :code) OR (:clientUuid IS NOT NULL AND clientUuid = :clientUuid) LIMIT 1")
    suspend fun find(code: String, clientUuid: String?): FarmerEntity?
}

@Dao
interface PendingFarmerDao {
    @Upsert
    suspend fun upsert(farmer: PendingFarmerEntity)

    @Query("SELECT * FROM pending_farmers WHERE state = 'PENDING' ORDER BY createdAtMillis LIMIT :limit")
    suspend fun toUpload(limit: Int): List<PendingFarmerEntity>

    @Query("SELECT * FROM pending_farmers ORDER BY createdAtMillis DESC")
    fun all(): Flow<List<PendingFarmerEntity>>

    @Query("SELECT * FROM pending_farmers WHERE clientUuid = :clientUuid")
    suspend fun get(clientUuid: String): PendingFarmerEntity?

    @Query("SELECT * FROM pending_farmers WHERE phone = :phone OR nationalId = :nationalId LIMIT 1")
    suspend fun findClash(phone: String, nationalId: String): PendingFarmerEntity?

    @Query("SELECT COUNT(*) FROM pending_farmers")
    fun count(): Flow<Int>

    @Query("DELETE FROM pending_farmers WHERE clientUuid = :clientUuid")
    suspend fun delete(clientUuid: String)

    @Query("UPDATE pending_farmers SET state = 'ERROR', error = :error, attempts = attempts + 1 WHERE clientUuid = :clientUuid")
    suspend fun markError(clientUuid: String, error: String)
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

    @Query("SELECT * FROM deliveries WHERE createdAtMillis >= :since ORDER BY createdAtMillis DESC")
    fun since(since: Long): Flow<List<DeliveryEntity>>

    @Query("SELECT * FROM deliveries WHERE clientUuid = :clientUuid")
    fun watch(clientUuid: String): Flow<DeliveryEntity?>

    @Query("SELECT * FROM deliveries WHERE clientUuid = :clientUuid")
    suspend fun get(clientUuid: String): DeliveryEntity?

    @androidx.room.Update
    suspend fun update(delivery: DeliveryEntity)

    /** Only a delivery the server rejected can be deleted: it never reached the server. */
    @Query("DELETE FROM deliveries WHERE clientUuid = :clientUuid AND state = 'ERROR'")
    suspend fun deleteRejected(clientUuid: String): Int

    /** Rows still to upload. A row the server rejected is retried at most 5 times. */
    @Query(
        "SELECT * FROM deliveries WHERE state != 'SYNCED' AND attempts < 5 AND farmerCode != '' " +
            "ORDER BY createdAtMillis LIMIT :limit"
    )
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

    /** Point deliveries for an offline-registered farmer at the farmer code the server gave them. */
    @Query(
        "UPDATE deliveries SET farmerCode = :farmerCode, farmerName = :farmerName " +
            "WHERE farmerClientUuid = :farmerClientUuid AND state != 'SYNCED'"
    )
    suspend fun assignFarmer(farmerClientUuid: String, farmerCode: String, farmerName: String)

    @Query("UPDATE deliveries SET farmerName = :farmerName WHERE farmerClientUuid = :farmerClientUuid AND farmerCode = ''")
    suspend fun renameLocalFarmer(farmerClientUuid: String, farmerName: String)
}
