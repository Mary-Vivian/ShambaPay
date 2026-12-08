package ke.shambapay.clerk.data

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

/**
 * A farmer the clerk can pick. Farmers registered on this phone and not yet uploaded
 * have a negative [id], an empty [farmerCode] and their [clientUuid]; the row is
 * replaced by the server's farmer once the registration uploads.
 */
@Entity(tableName = "farmers", indices = [Index("farmerCode"), Index("phone")])
data class FarmerEntity(
    @PrimaryKey val id: Long,
    val farmerCode: String,
    val fullName: String,
    val phone: String,
    val collectionPoint: Long,
    val updatedAt: String,
    val clientUuid: String? = null,
) {
    val isLocal: Boolean get() = clientUuid != null
}

/** A farmer registered offline, waiting to upload. Deleted once the server accepts it. */
@Entity(tableName = "pending_farmers")
data class PendingFarmerEntity(
    @PrimaryKey val clientUuid: String,
    val fullName: String,
    val nationalId: String,
    val phone: String,
    val village: String,
    val ward: String,
    val county: String,
    val farmSizeAcres: String?,
    val crops: String,
    val groupName: String,
    val consentData: Boolean,
    val consentSms: Boolean,
    val language: String,
    val createdAtMillis: Long,
    val state: SyncState = SyncState.PENDING,
    val error: String? = null,
    val attempts: Int = 0,
    /** Set when the farmer was registered offline; [farmerCode] stays empty until that farmer uploads. */
    val farmerClientUuid: String? = null,
    /** Price per kg on the phone when saved, for the receipt given at the scale. The server's price is final. */
    val estimatedPricePerKg: String? = null,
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
    /** Set when the farmer was registered offline; [farmerCode] stays empty until that farmer uploads. */
    val farmerClientUuid: String? = null,
    /** Price per kg on the phone when saved, for the receipt given at the scale. The server's price is final. */
    val estimatedPricePerKg: String? = null,
)
