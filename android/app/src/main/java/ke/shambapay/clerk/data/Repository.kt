package ke.shambapay.clerk.data

import kotlinx.coroutines.flow.Flow
import java.math.BigDecimal
import java.math.RoundingMode
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.UUID

class Repository(private val db: AppDatabase, val session: Session) {
    val recent: Flow<List<DeliveryEntity>> = db.deliveries().recent()
    val unsyncedCount: Flow<Int> = db.deliveries().unsyncedCount()
    val prices: Flow<List<PriceEntity>> = db.prices().all()
    val farmerCount: Flow<Int> = db.farmers().count()

    private suspend fun api(): ShambaApi = ApiFactory.create(session.current().apiUrl, session)

    suspend fun login(apiUrl: String, email: String, password: String) {
        val r = ApiFactory.create(apiUrl, session).login(LoginRequest(email.trim().lowercase(), password))
        require(r.user.role == "clerk" || r.user.role == "owner") { "The phone app is for clerks. Accountants use the web app." }
        session.signIn(apiUrl, r.access, r.refresh, r.user.name, r.user.collectionPoint?.name)
    }

    suspend fun searchFarmers(q: String) = if (q.isBlank()) emptyList() else db.farmers().search(q.trim())

    /** Saves locally. Works with no signal; the sync worker uploads later. */
    suspend fun saveDelivery(
        farmer: FarmerEntity, price: PriceEntity, crates: Int, grossKg: BigDecimal, tareKg: BigDecimal,
        dryMatter: BigDecimal?, maturityPass: Boolean?,
    ): DeliveryEntity {
        val now = OffsetDateTime.now(ZoneId.of("Africa/Nairobi"))
        val d = DeliveryEntity(
            clientUuid = UUID.randomUUID().toString(),
            farmerCode = farmer.farmerCode,
            farmerName = farmer.fullName,
            crop = price.crop,
            variety = price.variety,
            grade = price.grade,
            crateCount = crates,
            grossKg = grossKg.setScale(2, RoundingMode.HALF_UP).toPlainString(),
            tareKg = tareKg.setScale(2, RoundingMode.HALF_UP).toPlainString(),
            dryMatterPct = dryMatter?.setScale(2, RoundingMode.HALF_UP)?.toPlainString(),
            maturityPass = maturityPass,
            deliveredAt = now.format(DateTimeFormatter.ISO_OFFSET_DATE_TIME),
            createdAtMillis = System.currentTimeMillis(),
        )
        db.deliveries().insert(d)
        return d
    }

    /** Pull farmer and price changes. Farmers are fetched incrementally by updated_at. */
    suspend fun refreshReferenceData() {
        val api = api()
        val since = session.current().farmersSyncedAt
        val farmers = api.farmers(since)
        db.farmers().upsert(farmers.results.map { FarmerEntity(it.id, it.farmerCode, it.fullName, it.phone, it.collectionPoint, it.updatedAt) })
        session.setFarmersSyncedAt(farmers.serverTime)
        val prices = api.prices().results
        db.prices().clear()
        db.prices().insertAll(prices.map { PriceEntity(it.crop, it.variety, it.grade, it.pricePerKg) })
    }

    /** Upload unsynced deliveries in batches. Returns how many are still unsynced. */
    suspend fun pushDeliveries(batchSize: Int = 50): Int {
        val api = api()
        while (true) {
            val batch = db.deliveries().unsynced(batchSize)
            if (batch.isEmpty()) break
            val response = api.sync(SyncRequest(batch.map { it.toUpload() }))
            for (r in response.results) {
                val d = r.delivery
                if ((r.result == "created" || r.result == "duplicate") && d != null) {
                    db.deliveries().markSynced(r.clientUuid, d.receiptNo, d.netKg, d.amount)
                } else {
                    db.deliveries().markError(r.clientUuid, r.errors?.toString()?.take(300) ?: "Rejected by server")
                }
            }
            if (batch.size < batchSize) break
        }
        return db.deliveries().unsynced(1000).count { it.state == SyncState.PENDING }
    }

    private fun DeliveryEntity.toUpload() = DeliveryUpload(
        clientUuid = clientUuid, farmer = farmerCode, crop = crop, variety = variety, grade = grade, crateCount = crateCount,
        grossKg = grossKg, tareKg = tareKg, dryMatterPct = dryMatterPct, maturityPass = maturityPass, deliveredAt = deliveredAt,
    )
}
