package ke.shambapay.clerk.data

import androidx.room.withTransaction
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
    val pendingFarmers: Flow<List<PendingFarmerEntity>> = db.pendingFarmers().all()
    val pendingFarmerCount: Flow<Int> = db.pendingFarmers().count()

    private suspend fun api(): ShambaApi = ApiFactory.create(session.current().apiUrl, session)

    suspend fun login(typedUrl: String, email: String, password: String) {
        val apiUrl = Validation.normalizeApiUrl(typedUrl)
        val r = ApiFactory.create(apiUrl, session).login(LoginRequest(email.trim().lowercase(), password))
        require(r.user.role == "clerk" || r.user.role == "owner") { "The phone app is for clerks. Accountants use the web app." }
        // A different clerk may have used this phone: start the farmer cache afresh,
        // keeping farmers registered here that have not uploaded yet.
        db.farmers().clearDownloaded()
        val point = r.user.collectionPoint
        session.signIn(apiUrl, r.access, r.refresh, r.user.name, r.user.role, point?.id, point?.name)
        // An owner has no collection point of their own. With only one in the business, use it;
        // with several, the owner picks one under Account.
        if (point == null) {
            runCatching { collectionPoints() }.getOrNull()?.singleOrNull()?.let { session.setCollectionPoint(it.id, it.name) }
        }
    }

    suspend fun collectionPoints(): List<CollectionPointDto> = api().collectionPoints().results.filter { it.isActive }

    suspend fun chooseCollectionPoint(point: CollectionPointDto) = session.setCollectionPoint(point.id, point.name)

    val farmerList = db.farmers().list()

    fun deliveriesSince(millis: Long) = db.deliveries().since(millis)

    /**
     * Registers a farmer on the phone, with or without signal. Returns the farmer to
     * record a delivery for straight away, or throws IllegalArgumentException with a
     * message for the clerk. [editing] is the clientUuid of a rejected registration being fixed.
     */
    suspend fun registerFarmer(form: FarmerForm, editing: String? = null): FarmerEntity {
        form.errors().values.firstOrNull()?.let { throw IllegalArgumentException(it) }
        val phone = Validation.normalizePhone(form.phone)!!
        val nationalId = Validation.normalizeNationalId(form.nationalId)!!
        db.farmers().byPhone(phone)?.takeIf { it.clientUuid != editing }?.let {
            throw IllegalArgumentException("${it.fullName} (${it.farmerCode.ifEmpty { "new" }}) already uses this phone number.")
        }
        db.pendingFarmers().findClash(phone, nationalId)?.takeIf { it.clientUuid != editing }?.let {
            throw IllegalArgumentException("${it.fullName} was already registered on this phone with this phone number or ID.")
        }
        val previous = editing?.let { db.pendingFarmers().get(it) }
        val now = System.currentTimeMillis()
        val pending = PendingFarmerEntity(
            clientUuid = previous?.clientUuid ?: UUID.randomUUID().toString(),
            fullName = form.fullName.trim(),
            nationalId = nationalId,
            phone = phone,
            village = form.village.trim(),
            ward = form.ward.trim(),
            county = form.county.trim(),
            farmSizeAcres = form.farmSizeAcres.trim().ifEmpty { null },
            crops = form.crops.trim(),
            groupName = form.groupName.trim(),
            consentData = form.consentData,
            consentSms = form.consentSms,
            language = if (form.language == "sw") "sw" else "en",
            createdAtMillis = previous?.createdAtMillis ?: now,
        )
        val local = FarmerEntity(
            id = -pending.createdAtMillis,
            farmerCode = "",
            fullName = pending.fullName,
            phone = phone,
            collectionPoint = 0,
            updatedAt = "",
            clientUuid = pending.clientUuid,
        )
        db.withTransaction {
            db.pendingFarmers().upsert(pending)
            db.farmers().upsert(listOf(local))
            db.deliveries().renameLocalFarmer(pending.clientUuid, pending.fullName)
        }
        return local
    }

    fun delivery(clientUuid: String) = db.deliveries().watch(clientUuid)

    suspend fun deliveryOnce(clientUuid: String) = db.deliveries().get(clientUuid)

    suspend fun farmerFor(d: DeliveryEntity) = db.farmers().find(d.farmerCode, d.farmerClientUuid)

    suspend fun deleteRejected(clientUuid: String) = db.deliveries().deleteRejected(clientUuid) > 0

    /** The farmer's M-Pesa phone for sending the receipt from this phone, if known here. */
    suspend fun farmerPhone(d: DeliveryEntity): String? = db.farmers().find(d.farmerCode, d.farmerClientUuid)?.phone

    suspend fun pendingFarmer(clientUuid: String) = db.pendingFarmers().get(clientUuid)

    /** Upload farmers registered offline. Their waiting deliveries get the new farmer code. */
    suspend fun pushFarmers() {
        val api = api()
        while (true) {
            val batch = db.pendingFarmers().toUpload(100)
            if (batch.isEmpty()) break
            val point = session.current().collectionPointId
            val response = api.syncFarmers(FarmerSyncRequest(batch.map { it.toUpload(point) }))
            for (r in response.results) {
                val f = r.farmer
                if (r.result in setOf("created", "duplicate", "matched") && f != null) {
                    db.withTransaction {
                        db.farmers().deleteLocal(r.clientUuid)
                        db.farmers().upsert(listOf(f.toEntity()))
                        db.deliveries().assignFarmer(r.clientUuid, f.farmerCode, f.fullName)
                        db.pendingFarmers().delete(r.clientUuid)
                    }
                } else {
                    db.pendingFarmers().markError(r.clientUuid, readableErrors(r.errors).take(300))
                }
            }
            if (batch.size < 100) break
        }
    }

    private fun PendingFarmerEntity.toUpload(point: Long?) = FarmerUpload(
        clientUuid = clientUuid, fullName = fullName, nationalId = nationalId, phone = phone, village = village, ward = ward,
        county = county, farmSizeAcres = farmSizeAcres,
        crops = crops.split(',').map { it.trim() }.filter { it.isNotEmpty() },
        groupName = groupName, consentData = consentData, consentSms = consentSms, language = language,
        collectionPoint = point,
    )

    private fun FarmerDto.toEntity() = FarmerEntity(id, farmerCode, fullName, phone, collectionPoint, updatedAt)

    suspend fun searchFarmers(q: String) = if (q.isBlank()) emptyList() else db.farmers().search(q.trim())

    /**
     * Saves locally. Works with no signal; the sync worker uploads later. With [editing],
     * corrects a delivery the server rejected: same clientUuid (the server never stored
     * it) and the original delivery time, then it is uploaded again.
     */
    suspend fun saveDelivery(
        farmer: FarmerEntity, price: PriceEntity, crates: Int, grossKg: BigDecimal, tareKg: BigDecimal,
        dryMatter: BigDecimal?, maturityPass: Boolean?, editing: String? = null,
    ): DeliveryEntity {
        val previous = editing?.let { db.deliveries().get(it) }
        require(editing == null || previous?.state == SyncState.ERROR) { "Only a rejected delivery can be changed on the phone." }
        val now = OffsetDateTime.now(ZoneId.of("Africa/Nairobi"))
        val d = DeliveryEntity(
            clientUuid = previous?.clientUuid ?: UUID.randomUUID().toString(),
            farmerCode = farmer.farmerCode,
            farmerClientUuid = farmer.clientUuid,
            estimatedPricePerKg = price.pricePerKg,
            farmerName = farmer.fullName,
            crop = price.crop,
            variety = price.variety,
            grade = price.grade,
            crateCount = crates,
            grossKg = grossKg.setScale(2, RoundingMode.HALF_UP).toPlainString(),
            tareKg = tareKg.setScale(2, RoundingMode.HALF_UP).toPlainString(),
            dryMatterPct = dryMatter?.setScale(2, RoundingMode.HALF_UP)?.toPlainString(),
            maturityPass = maturityPass,
            deliveredAt = previous?.deliveredAt ?: now.format(DateTimeFormatter.ISO_OFFSET_DATE_TIME),
            createdAtMillis = previous?.createdAtMillis ?: System.currentTimeMillis(),
        )
        if (previous != null) db.deliveries().update(d) else db.deliveries().insert(d)
        return d
    }

    /**
     * Pull farmer and price changes. Farmers come incrementally by (updated_at, id) in
     * pages; the cursor is saved after each page so a dropped connection resumes where
     * it stopped. Farmers the server lists as removed (suspended or moved to another
     * collection point) are deleted from the phone.
     */
    suspend fun refreshReferenceData() {
        val api = api()
        do {
            val s = session.current()
            val page = api.farmers(s.farmersSyncedAt, if (s.farmersSyncedAt != null) s.farmersAfterId ?: 0 else null)
            db.withTransaction {
                if (page.removed.isNotEmpty()) db.farmers().deleteByIds(page.removed)
                db.farmers().upsert(page.results.map { it.toEntity() })
            }
            session.setFarmersSyncedAt(page.serverTime, page.afterId)
        } while (page.hasMore)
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
            val point = session.current().collectionPointId
            val response = api.sync(SyncRequest(batch.map { it.toUpload(point) }))
            for (r in response.results) {
                val d = r.delivery
                if ((r.result == "created" || r.result == "duplicate") && d != null) {
                    db.deliveries().markSynced(r.clientUuid, d.receiptNo, d.netKg, d.amount)
                } else {
                    db.deliveries().markError(r.clientUuid, readableErrors(r.errors).take(300))
                }
            }
            if (batch.size < batchSize) break
        }
        return db.deliveries().unsynced(1000).count { it.state == SyncState.PENDING }
    }

    private fun DeliveryEntity.toUpload(point: Long?) = DeliveryUpload(
        clientUuid = clientUuid, farmer = farmerCode, crop = crop, variety = variety, grade = grade, crateCount = crateCount,
        grossKg = grossKg, tareKg = tareKg, dryMatterPct = dryMatterPct, maturityPass = maturityPass, deliveredAt = deliveredAt,
        collectionPoint = point,
    )
}
