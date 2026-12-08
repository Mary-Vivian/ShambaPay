package ke.shambapay.clerk.ui

import android.app.Application
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.view.View
import androidx.activity.ComponentActivity
import androidx.compose.runtime.Composable
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import ke.shambapay.clerk.data.CollectionPointDto
import ke.shambapay.clerk.data.DeliveryEntity
import ke.shambapay.clerk.data.FarmerEntity
import ke.shambapay.clerk.data.FarmerForm
import ke.shambapay.clerk.data.PendingFarmerEntity
import ke.shambapay.clerk.data.PriceEntity
import ke.shambapay.clerk.data.SyncState
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/**
 * Renders each screen with sample data to app/build/screenshots, so the design can be
 * checked without a phone. Run with: ./gradlew testDebugUnitTest -Pscreenshots
 * The header photo is left out (no network in tests), so headers show the green fallback.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w393dp-h851dp-xhdpi", application = Application::class)
class ScreenshotTest {
    @get:Rule
    val compose = createAndroidComposeRule<ComponentActivity>()

    // Draws the screen onto a bitmap directly. Compose's captureToImage() waits for a
    // frame-commit callback that Robolectric never sends, so it always timed out.
    private fun shoot(name: String, content: @Composable () -> Unit) {
        compose.setContent { ShambaPayTheme { content() } }
        compose.waitForIdle()
        lateinit var bitmap: Bitmap
        compose.runOnIdle {
            val view = compose.activity.findViewById<View>(android.R.id.content)
            bitmap = Bitmap.createBitmap(view.width, view.height, Bitmap.Config.ARGB_8888)
            Canvas(bitmap).apply { drawColor(Color.WHITE) }.also { view.draw(it) }
        }
        val dir = File("build/screenshots").apply { mkdirs() }
        File(dir, "$name.png").outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test
    fun login() = shoot("01-sign-in") {
        LoginContent("https://shambapay-api.onrender.com/api/v1/", busy = false, photoUrl = null, onLogin = { _, _, _ -> })
    }

    @Test
    fun home() = shoot("02-home") { TabFrame(Tab.Home, {}) { HomeContent(Samples.home, HomeActions(), photoUrl = null) } }

    @Test
    @Config(qualifiers = "w393dp-h2300dp-xhdpi")
    fun homeFull() = shoot("03-home-scrolled") { TabFrame(Tab.Home, {}) { HomeContent(Samples.home, HomeActions(), photoUrl = null) } }

    @Test
    fun homeNewBusiness() = shoot("04-home-new-business") {
        TabFrame(Tab.Home, {}) {
            HomeContent(
                HomeUi("Gichia Owner", null, needsPoint = true, today = emptyList(), recent = emptyList(), unsynced = 0,
                    farmersOnPhone = 0, newFarmers = emptyList(), prices = emptyList()),
                HomeActions(), photoUrl = null,
            )
        }
    }

    @Test
    fun deliveries() = shoot("05-deliveries") {
        TabFrame(Tab.Deliveries, {}, fab = { RecordFab("Record delivery") {} }) {
            DeliveriesContent(Samples.deliveries, Samples.today, 0, {}, {}, {})
        }
    }

    @Test
    fun farmers() = shoot("06-farmers") {
        TabFrame(Tab.Farmers, {}, fab = { RecordFab("Register farmer") {} }) {
            FarmersContent(Samples.farmers, Samples.pending, "", {}, 0, {}, {}, {})
        }
    }

    @Test
    fun prices() = shoot("07-prices") { TabFrame(Tab.Prices, {}) { PricesContent(Samples.prices) {} } }

    @Test
    fun account() = shoot("08-account") {
        TabFrame(Tab.Account, {}) {
            AccountContent(
                AccountUi("Grace Owner", "owner", "Kangema buying centre", "shambapay-api.onrender.com", 124, 3, 2, "0.2.0 (57)"),
                listOf(CollectionPointDto(1, "Kangema buying centre"), CollectionPointDto(2, "Kandara buying centre")),
                {}, {}, {}, {},
            )
        }
    }

    @Test
    fun record() = shoot("09-record-delivery") {
        RecordContent(
            editing = false, prices = Samples.prices, results = emptyList(), onQuery = {},
            draft = RecordDraft(Samples.farmers[0], "avocado", "hass", "grade_1", "6", "152.5"),
            pickedFarmer = null, onBack = {}, onRegister = {}, onSave = { _, _ -> },
        )
    }

    @Test
    fun recordSearch() = shoot("10-record-pick-farmer") {
        RecordContent(
            editing = false, prices = Samples.prices, results = Samples.farmers.take(3), onQuery = {},
            draft = null, pickedFarmer = null, onBack = {}, onRegister = {}, onSave = { _, _ -> },
        )
    }

    @Test
    fun register() = shoot("11-register-farmer") {
        RegisterContent(
            editing = true,
            initial = FarmerForm("Ann Wairimu", "29876543", "0722555111", "Kiharu", "Mugoiri", "Murang'a", "1.5", "avocado", "Kiharu SHG", true, true),
            rejected = "M-Pesa phone: Another farmer already uses this number.",
            onBack = {}, onSave = {},
        )
    }

    @Test
    fun receipt() = shoot("12-receipt") {
        val d = Samples.deliveries[1]
        ReceiptContent(d, ke.shambapay.clerk.data.Receipt.text(d, "Jane Clerk", "Kangema buying centre"), "254722100200", {}, {}, {}, {}, {}, {})
    }
}

private object Samples {
    private val now = System.currentTimeMillis()
    private const val MIN = 60_000L

    val prices = listOf(
        PriceEntity("avocado", "hass", "grade_1", "120.00"),
        PriceEntity("avocado", "hass", "grade_2", "90.00"),
        PriceEntity("avocado", "fuerte", "grade_1", "80.00"),
        PriceEntity("mango", "apple", "grade_1", "45.00"),
        PriceEntity("mango", "ngowe", "grade_1", "40.00"),
    )

    val farmers = listOf(
        FarmerEntity(12, "FM-00012", "Wanjiku Kamau", "254712345678", 1, ""),
        FarmerEntity(27, "FM-00027", "Peter Mwangi", "254722100200", 1, ""),
        FarmerEntity(31, "FM-00031", "Grace Njeri", "254733300400", 1, ""),
        FarmerEntity(-1, "", "Joseph Otieno", "254745600700", 0, "", clientUuid = "u1"),
        FarmerEntity(-2, "", "Ann Wairimu", "254722555111", 0, "", clientUuid = "u2"),
        FarmerEntity(44, "FM-00044", "Mary Achieng", "254711222333", 1, ""),
    )

    val pending = listOf(
        PendingFarmerEntity("u1", "Joseph Otieno", "30111222", "254745600700", "Kiharu", "", "Murang'a", null, "avocado", "", true, true,
            "sw", now - 30 * MIN),
        PendingFarmerEntity("u2", "Ann Wairimu", "29876543", "254722555111", "Kiharu", "", "Murang'a", "1.5", "avocado", "", true, true,
            "en", now - 90 * MIN, state = SyncState.ERROR, error = "M-Pesa phone: Another farmer already uses this number."),
    )

    private fun delivery(
        id: String, farmer: FarmerEntity, crop: String, variety: String, grade: String, gross: String, tare: String, ago: Long,
        state: SyncState, price: String, receipt: String? = null, net: String? = null, amount: String? = null, error: String? = null,
    ) = DeliveryEntity(
        clientUuid = id, farmerCode = farmer.farmerCode, farmerName = farmer.fullName, crop = crop, variety = variety, grade = grade,
        crateCount = 6, grossKg = gross, tareKg = tare, dryMatterPct = if (crop == "avocado") "24.5" else null,
        maturityPass = if (crop == "avocado") true else null, deliveredAt = "2026-12-08T09:15:00+03:00", createdAtMillis = now - ago,
        state = state, receiptNo = receipt, netKg = net, amount = amount, error = error, farmerClientUuid = farmer.clientUuid,
        estimatedPricePerKg = price,
    )

    val deliveries = listOf(
        delivery("d1", farmers[0], "avocado", "hass", "grade_1", "152.50", "7.50", 20 * MIN, SyncState.SYNCED, "120.00", "R-000184", "145.00", "17400.00"),
        delivery("d2", farmers[1], "avocado", "hass", "grade_2", "98.00", "5.00", 45 * MIN, SyncState.PENDING, "90.00"),
        delivery("d3", farmers[2], "mango", "apple", "grade_1", "64.00", "3.75", 70 * MIN, SyncState.ERROR, "45.00",
            error = "No price for mango apple grade 1 today."),
        delivery("d4", farmers[3], "avocado", "hass", "grade_1", "40.00", "2.50", 95 * MIN, SyncState.PENDING, "120.00"),
        delivery("d5", farmers[5], "avocado", "fuerte", "grade_1", "210.00", "10.00", 26 * 60 * MIN, SyncState.SYNCED, "80.00", "R-000171",
            "200.00", "16000.00"),
    )

    val today = deliveries.take(4)

    val home = HomeUi(
        name = "Jane Clerk", point = "Kangema buying centre", needsPoint = false, today = today, recent = deliveries, unsynced = 3,
        farmersOnPhone = 124, newFarmers = pending, prices = prices,
    )
}
