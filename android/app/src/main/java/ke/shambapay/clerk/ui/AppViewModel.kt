package ke.shambapay.clerk.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import ke.shambapay.clerk.ShambaPayApp
import ke.shambapay.clerk.data.CollectionPointDto
import ke.shambapay.clerk.data.DeliveryEntity
import ke.shambapay.clerk.data.FarmerEntity
import ke.shambapay.clerk.data.FarmerForm
import ke.shambapay.clerk.data.PendingFarmerEntity
import ke.shambapay.clerk.data.PriceEntity
import ke.shambapay.clerk.data.SessionInfo
import ke.shambapay.clerk.sync.SyncWorker
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.serialization.SerializationException
import retrofit2.HttpException
import java.math.BigDecimal
import java.net.SocketTimeoutException
import java.net.UnknownHostException

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val repo = (app as ShambaPayApp).repository

    val session: StateFlow<SessionInfo?> = repo.session.flow.stateIn(viewModelScope, SharingStarted.Eagerly, null)
    val recent: StateFlow<List<DeliveryEntity>> = repo.recent.stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())
    val unsynced: StateFlow<Int> = repo.unsyncedCount.stateIn(viewModelScope, SharingStarted.Eagerly, 0)
    val prices: StateFlow<List<PriceEntity>> = repo.prices.stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())
    val farmerCount: StateFlow<Int> = repo.farmerCount.stateIn(viewModelScope, SharingStarted.Eagerly, 0)
    val pendingFarmers: StateFlow<List<PendingFarmerEntity>> =
        repo.pendingFarmers.stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())
    val farmerList: StateFlow<List<FarmerEntity>> = repo.farmerList.stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())

    /** Deliveries saved on this phone since [millis], newest first, for today's totals. */
    fun deliveriesSince(millis: Long) = repo.deliveriesSince(millis)

    private val _points = MutableStateFlow<List<CollectionPointDto>?>(null)
    /** Collection points an owner can choose from; null until loaded. */
    val points = _points.asStateFlow()

    fun loadPoints() = viewModelScope.launch {
        try {
            _points.value = repo.collectionPoints()
        } catch (e: Exception) {
            _message.value = "Could not load collection points. Check the phone has internet and try again."
        }
    }

    fun choosePoint(point: CollectionPointDto) = viewModelScope.launch {
        repo.chooseCollectionPoint(point)
        _message.value = "This phone now records for ${point.name}."
    }

    private val _busy = MutableStateFlow(false)
    val busy = _busy.asStateFlow()
    private val _message = MutableStateFlow<String?>(null)
    val message = _message.asStateFlow()
    private val _farmerResults = MutableStateFlow<List<FarmerEntity>>(emptyList())
    val farmerResults = _farmerResults.asStateFlow()

    fun clearMessage() {
        _message.value = null
    }

    fun login(apiUrl: String, email: String, password: String) = viewModelScope.launch {
        _busy.value = true
        try {
            repo.login(apiUrl.trim(), email, password)
            repo.refreshReferenceData()
            SyncWorker.syncNow(getApplication())
        } catch (e: HttpException) {
            _message.value = when (e.code()) {
                401 -> "Wrong email or password."
                404, 405 -> "No ShambaPay server answers at that address. Use the server address from your administrator, not the website address."
                429 -> "Too many sign-in attempts. Wait a minute and try again."
                else -> "Server error ${e.code()}. Try again in a minute."
            }
        } catch (e: SerializationException) {
            _message.value = "That address is not a ShambaPay server. Check the server address."
        } catch (e: IllegalArgumentException) {
            _message.value = e.message
        } catch (e: SocketTimeoutException) {
            _message.value = "The server took too long to answer. It sleeps when nobody uses it and can take a minute to wake up. Tap Sign in again."
        } catch (e: UnknownHostException) {
            _message.value = "Could not find the server. Check the server address and that the phone has internet."
        } catch (e: Exception) {
            _message.value = "Could not reach the server: ${e.message}"
        } finally {
            _busy.value = false
        }
    }

    fun searchFarmers(q: String) = viewModelScope.launch { _farmerResults.value = repo.searchFarmers(q) }

    fun save(
        farmer: FarmerEntity, price: PriceEntity, crates: Int, gross: BigDecimal, tare: BigDecimal,
        dryMatter: BigDecimal?, maturityPass: Boolean?, editing: String? = null, onSaved: (DeliveryEntity) -> Unit,
    ) = viewModelScope.launch {
        try {
            val d = repo.saveDelivery(farmer, price, crates, gross, tare, dryMatter, maturityPass, editing)
            SyncWorker.syncNow(getApplication())
            _message.value = if (editing != null) "Corrected. It uploads again when there is signal."
            else "Saved for ${farmer.fullName}. It uploads when there is signal."
            onSaved(d)
        } catch (e: IllegalArgumentException) {
            _message.value = e.message
        }
    }

    suspend fun deliveryOnce(clientUuid: String) = repo.deliveryOnce(clientUuid)

    suspend fun farmerFor(d: DeliveryEntity) = repo.farmerFor(d)

    fun deleteRejected(clientUuid: String, onDeleted: () -> Unit) = viewModelScope.launch {
        if (repo.deleteRejected(clientUuid)) {
            _message.value = "Rejected delivery deleted from this phone."
            onDeleted()
        }
    }

    fun delivery(clientUuid: String) = repo.delivery(clientUuid)

    suspend fun farmerPhone(d: DeliveryEntity) = repo.farmerPhone(d)

    /** Farmer picked for the next delivery, e.g. one just registered. */
    private val _selectedFarmer = MutableStateFlow<FarmerEntity?>(null)
    val selectedFarmer = _selectedFarmer.asStateFlow()

    fun consumeSelectedFarmer(): FarmerEntity? = _selectedFarmer.value.also { _selectedFarmer.value = null }

    /** Start the next delivery with this farmer, e.g. picked on the Farmers tab. */
    fun pickFarmer(farmer: FarmerEntity) {
        _selectedFarmer.value = farmer
    }

    suspend fun pendingFarmer(clientUuid: String): PendingFarmerEntity? = repo.pendingFarmer(clientUuid)

    fun registerFarmer(form: FarmerForm, editing: String?, onSaved: (FarmerEntity) -> Unit) = viewModelScope.launch {
        try {
            val farmer = repo.registerFarmer(form, editing)
            SyncWorker.syncNow(getApplication())
            if (editing == null) _selectedFarmer.value = farmer
            _message.value = "${farmer.fullName} saved. The farmer code arrives when the phone uploads."
            onSaved(farmer)
        } catch (e: IllegalArgumentException) {
            _message.value = e.message
        }
    }

    fun syncNow() {
        SyncWorker.syncNow(getApplication())
        _message.value = "Sync queued. It runs as soon as the phone is online."
    }

    fun signOut() = viewModelScope.launch {
        if (unsynced.value > 0 || pendingFarmers.value.isNotEmpty()) {
            _message.value = "Upload the ${unsynced.value} deliveries and ${pendingFarmers.value.size} new farmers on this phone before signing out."
            return@launch
        }
        repo.session.signOut()
    }
}
