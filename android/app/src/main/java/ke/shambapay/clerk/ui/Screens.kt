package ke.shambapay.clerk.ui

import android.content.Intent
import android.net.Uri
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import ke.shambapay.clerk.BuildConfig
import ke.shambapay.clerk.data.FarmerEntity
import ke.shambapay.clerk.data.FarmerForm
import ke.shambapay.clerk.data.Receipt
import ke.shambapay.clerk.data.SessionInfo
import ke.shambapay.clerk.data.SyncState

@Composable
fun ShambaPayRoot(vm: AppViewModel = viewModel()) {
    ShambaPayTheme {
        val session by vm.session.collectAsState()
        val s = session ?: return@ShambaPayTheme
        if (s.access == null) {
            val busy by vm.busy.collectAsState()
            val host = remember { SnackbarHostState() }
            Messages(vm, host)
            LoginContent(s.apiUrl, busy, FIELDS_PHOTO, onLogin = { url, email, password -> vm.login(url, email, password) }, snackbar = host)
        } else {
            val nav = rememberNavController()
            NavHost(nav, startDestination = "tabs") {
                composable("tabs") { MainTabs(vm, s, nav) }
                composable(
                    "record?edit={edit}",
                    arguments = listOf(navArgument("edit") { type = NavType.StringType; nullable = true; defaultValue = null }),
                ) { entry ->
                    val editing = entry.arguments?.getString("edit")
                    RecordScreen(vm, editing, onBack = { nav.popBackStack() }, onRegister = { nav.navigate("register") },
                        onSaved = { id -> if (editing != null) nav.popBackStack() else nav.navigate("receipt/$id") })
                }
                composable("receipt/{id}") { entry ->
                    ReceiptScreen(vm, entry.arguments?.getString("id") ?: "", s,
                        onNext = { nav.popBackStack() },
                        onHome = { nav.popBackStack("tabs", inclusive = false) },
                        onFix = { nav.navigate("record?edit=$it") })
                }
                composable(
                    "register?edit={edit}",
                    arguments = listOf(navArgument("edit") { type = NavType.StringType; nullable = true; defaultValue = null }),
                ) { entry ->
                    val editing = entry.arguments?.getString("edit")
                    RegisterScreen(vm, editing, onBack = { nav.popBackStack() }, onSaved = {
                        // A new farmer goes straight to their first delivery; the record screen picks them up.
                        val fromRecord = nav.previousBackStackEntry?.destination?.route?.startsWith("record") == true
                        nav.popBackStack()
                        if (editing == null && !fromRecord) nav.navigate("record")
                    })
                }
            }
        }
    }
}

@Composable
private fun Messages(vm: AppViewModel, host: SnackbarHostState) {
    val message by vm.message.collectAsState()
    LaunchedEffect(message) {
        message?.let {
            host.showSnackbar(it)
            vm.clearMessage()
        }
    }
}

@Composable
private fun MainTabs(vm: AppViewModel, s: SessionInfo, nav: NavHostController) {
    var tab by rememberSaveable { mutableStateOf(Tab.Home) }
    var deliveryFilter by rememberSaveable { mutableIntStateOf(0) }
    var farmerFilter by rememberSaveable { mutableIntStateOf(0) }
    var farmerQuery by rememberSaveable { mutableStateOf("") }
    val host = remember { SnackbarHostState() }
    Messages(vm, host)

    val recent by vm.recent.collectAsState()
    val unsynced by vm.unsynced.collectAsState()
    val farmerCount by vm.farmerCount.collectAsState()
    val pending by vm.pendingFarmers.collectAsState()
    val prices by vm.prices.collectAsState()
    val dayStart = startOfToday()
    val today by remember(dayStart) { vm.deliveriesSince(dayStart) }.collectAsState(initial = emptyList())

    val record = { nav.navigate("record") }
    val pick = { f: FarmerEntity ->
        vm.pickFarmer(f)
        nav.navigate("record")
    }

    TabFrame(
        tab, { tab = it }, host,
        fab = {
            when (tab) {
                Tab.Deliveries -> RecordFab("Record delivery", record)
                Tab.Farmers -> RecordFab("Register farmer") { nav.navigate("register") }
                else -> {}
            }
        },
    ) {
        when (tab) {
            Tab.Home -> HomeContent(
                HomeUi(
                    name = s.userName ?: "", point = s.collectionPoint, needsPoint = s.role == "owner" && s.collectionPointId == null,
                    today = today, recent = recent, unsynced = unsynced, farmersOnPhone = farmerCount, newFarmers = pending, prices = prices,
                ),
                HomeActions(
                    onRecord = record,
                    onRegister = { nav.navigate("register") },
                    onFindFarmer = { tab = Tab.Farmers },
                    onPrices = { tab = Tab.Prices },
                    onSync = { vm.syncNow() },
                    onOpenDelivery = { nav.navigate("receipt/$it") },
                    onAllDeliveries = { deliveryFilter = 0; tab = Tab.Deliveries },
                    onRejected = { deliveryFilter = 3; tab = Tab.Deliveries },
                    onFixFarmer = { nav.navigate("register?edit=$it") },
                    onChoosePoint = { tab = Tab.Account },
                ),
                FIELDS_PHOTO,
            )
            Tab.Deliveries -> DeliveriesContent(recent, today, deliveryFilter, { deliveryFilter = it },
                onOpen = { nav.navigate("receipt/$it") }, onSync = { vm.syncNow() })
            Tab.Farmers -> {
                val all by vm.farmerList.collectAsState()
                val results by vm.farmerResults.collectAsState()
                LaunchedEffect(farmerQuery) { vm.searchFarmers(farmerQuery) }
                FarmersContent(
                    if (farmerQuery.isBlank()) all else results, pending, farmerQuery, { farmerQuery = it },
                    farmerFilter, { farmerFilter = it }, onPick = pick, onFix = { nav.navigate("register?edit=$it") },
                )
            }
            Tab.Prices -> PricesContent(prices, onSync = { vm.syncNow() })
            Tab.Account -> {
                val points by vm.points.collectAsState()
                AccountContent(
                    AccountUi(
                        name = s.userName ?: "", role = s.role, point = s.collectionPoint,
                        server = s.apiUrl.removePrefix("https://").removePrefix("http://").substringBefore('/'),
                        farmersOnPhone = farmerCount, unsynced = unsynced, newFarmers = pending.size,
                        version = "${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})",
                    ),
                    points, onLoadPoints = { vm.loadPoints() }, onChoosePoint = { vm.choosePoint(it) },
                    onSync = { vm.syncNow() }, onSignOut = { vm.signOut() },
                )
            }
        }
    }
}

@Composable
private fun RecordScreen(vm: AppViewModel, editing: String?, onBack: () -> Unit, onRegister: () -> Unit, onSaved: (String) -> Unit) {
    val prices by vm.prices.collectAsState()
    val results by vm.farmerResults.collectAsState()
    val picked by vm.selectedFarmer.collectAsState()
    var draft by remember { mutableStateOf<RecordDraft?>(null) }
    val host = remember { SnackbarHostState() }
    Messages(vm, host)
    // Coming back from registering a farmer, or from the Farmers tab: start with that farmer.
    LaunchedEffect(picked) { if (picked != null) vm.consumeSelectedFarmer() }
    // Fixing a rejected delivery: start from what was entered.
    LaunchedEffect(editing) {
        val d = editing?.let { vm.deliveryOnce(it) } ?: return@LaunchedEffect
        val farmer = vm.farmerFor(d) ?: FarmerEntity(0, d.farmerCode, d.farmerName, "", 0, "", d.farmerClientUuid)
        draft = RecordDraft(farmer, d.crop, d.variety, d.grade, d.crateCount.toString(), d.grossKg, d.tareKg, d.dryMatterPct ?: "", d.maturityPass)
    }
    RecordContent(
        editing = editing != null, prices = prices, results = results, onQuery = { vm.searchFarmers(it) },
        draft = draft, pickedFarmer = picked, onBack = onBack, onRegister = onRegister, snackbar = host,
        onSave = { input, reset ->
            vm.save(input.farmer, input.price, input.crates, input.gross, input.tare, input.dryMatter, input.maturity, editing = editing) { saved ->
                reset()
                onSaved(saved.clientUuid)
            }
        },
    )
}

@Composable
private fun RegisterScreen(vm: AppViewModel, editing: String?, onBack: () -> Unit, onSaved: () -> Unit) {
    var initial by remember { mutableStateOf<FarmerForm?>(null) }
    var rejected by remember { mutableStateOf<String?>(null) }
    val host = remember { SnackbarHostState() }
    Messages(vm, host)
    LaunchedEffect(editing) {
        if (editing != null) vm.pendingFarmer(editing)?.let { initial = FarmerForm.from(it); rejected = it.error }
    }
    RegisterContent(
        editing = editing != null, initial = initial, rejected = rejected, onBack = onBack, snackbar = host,
        onSave = { form -> vm.registerFarmer(form, editing) { onSaved() } },
    )
}

@Composable
private fun ReceiptScreen(vm: AppViewModel, clientUuid: String, s: SessionInfo, onNext: () -> Unit, onHome: () -> Unit, onFix: (String) -> Unit) {
    var confirmDelete by remember { mutableStateOf(false) }
    val delivery by remember(clientUuid) { vm.delivery(clientUuid) }.collectAsState(initial = null)
    val d = delivery
    var phone by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(d?.farmerCode, d?.farmerClientUuid) { if (d != null) phone = vm.farmerPhone(d) }
    val context = LocalContext.current
    val text = d?.let { Receipt.text(it, s.userName, s.collectionPoint) } ?: ""

    ReceiptContent(
        d, text, phone,
        onSms = {
            val to = phone?.let { "+$it" } ?: ""
            val intent = Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:$to")).putExtra("sms_body", text)
            runCatching { context.startActivity(intent) }
        },
        onShare = {
            val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
            runCatching { context.startActivity(Intent.createChooser(send, "Share receipt")) }
        },
        onNext = onNext, onHome = onHome,
        onFix = { if (d != null) onFix(d.clientUuid) },
        onDelete = { if (d?.state == SyncState.ERROR) confirmDelete = true },
    )
    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("Delete this delivery?") },
            text = { Text("It was never accepted by the server, so nothing is lost there. This cannot be undone on the phone.") },
            confirmButton = { TextButton(onClick = { confirmDelete = false; vm.deleteRejected(clientUuid) { onHome() } }) { Text("Delete") } },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text("Keep") } },
        )
    }
}
