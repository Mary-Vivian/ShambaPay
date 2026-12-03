package ke.shambapay.clerk.data

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(tableName = "farmers", indices = [Index("farmerCode"), Index("phone")])
data class FarmerEntity(
    @PrimaryKey val id: Long,
    val farmerCode: String,
    val fullName: String,
    val phone: String,
    val collectionPoint: Long,
    val updatedAt: String,
)

@Entity(tableName = "prices", primaryKeys = ["crop", "variety", "grade"])
data class PriceEntity(
    val crop: String,
    val variety: String,
    val grade: String,
    val pricePerKg: String,
)

enum class SyncState { PENDING, SYNCED, ERROR }

/**
 * A delivery captured on the phone. [clientUuid] is generated when the clerk saves,
 * so uploading the same row twice (retry, flaky signal) can never create a second
 * delivery on the server: the API returns the stored one as "duplicate".
 */
@Entity(tableName = "deliveries", indices = [Index("state"), Index("createdAtMillis")])
data class DeliveryEntity(
    @PrimaryKey val clientUuid: String,
    val farmerCode: String,
    val farmerName: String,
    val crop: String,
    val variety: String,
    val grade: String,
    val crateCount: Int,
    val grossKg: String,
    val tareKg: String,
    val dryMatterPct: String?,
    val maturityPass: Boolean?,
    val deliveredAt: String,
    val createdAtMillis: Long,
    val state: SyncState = SyncState.PENDING,
    val receiptNo: String? = null,
    val netKg: String? = null,
    val amount: String? = null,
    val error: String? = null,
    val attempts: Int = 0,
)
