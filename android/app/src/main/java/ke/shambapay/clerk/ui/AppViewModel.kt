package ke.shambapay.clerk.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import ke.shambapay.clerk.ShambaPayApp
import ke.shambapay.clerk.data.DeliveryEntity
import ke.shambapay.clerk.data.FarmerEntity
import ke.shambapay.clerk.data.PriceEntity
import ke.shambapay.clerk.data.SessionInfo
import ke.shambapay.clerk.sync.SyncWorker
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import retrofit2.HttpException
import java.math.BigDecimal

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val repo = (app as ShambaPayApp).repository

    val session: StateFlow<SessionInfo?> = repo.session.flow.stateIn(viewModelScope, SharingStarted.Eagerly, null)
    val recent: StateFlow<List<DeliveryEntity>> = repo.recent.stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())
    val unsynced: StateFlow<Int> = repo.unsyncedCount.stateIn(viewModelScope, SharingStarted.Eagerly, 0)
    val prices: StateFlow<List<PriceEntity>> = repo.prices.stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())
    val farmerCount: StateFlow<Int> = repo.farmerCount.stateIn(viewModelScope, SharingStarted.Eagerly, 0)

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
            _message.value = if (e.code() == 401) "Wrong email or password." else "Server error ${e.code()}."
        } catch (e: IllegalArgumentException) {
            _message.value = e.message
        } catch (e: Exception) {
            _message.value = "Could not reach the server: ${e.message}"
        } finally {
            _busy.value = false
        }
    }

    fun searchFarmers(q: String) = viewModelScope.launch { _farmerResults.value = repo.searchFarmers(q) }

    fun save(
        farmer: FarmerEntity, price: PriceEntity, crates: Int, gross: BigDecimal, tare: BigDecimal,
        dryMatter: BigDecimal?, maturityPass: Boolean?, onSaved: () -> Unit,
    ) = viewModelScope.launch {
        repo.saveDelivery(farmer, price, crates, gross, tare, dryMatter, maturityPass)
        SyncWorker.syncNow(getApplication())
        _message.value = "Saved for ${farmer.fullName}. It uploads when there is signal."
        onSaved()
    }

    fun syncNow() {
        SyncWorker.syncNow(getApplication())
        _message.value = "Sync queued. It runs as soon as the phone is online."
    }

    fun signOut() = viewModelScope.launch {
        if (unsynced.value > 0) {
            _message.value = "Upload the ${unsynced.value} unsynced deliveries before signing out."
            return@launch
        }
        repo.session.signOut()
    }
}
