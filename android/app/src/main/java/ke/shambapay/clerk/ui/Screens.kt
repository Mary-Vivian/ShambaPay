@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)

package ke.shambapay.clerk.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.Checkbox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.foundation.isSystemInDarkTheme
import android.content.Intent
import android.net.Uri
import androidx.compose.ui.Alignment
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.NavType
import androidx.navigation.navArgument
import ke.shambapay.clerk.data.DeliveryEntity
import ke.shambapay.clerk.data.FarmerEntity
import ke.shambapay.clerk.data.FarmerForm
import ke.shambapay.clerk.data.PriceEntity
import ke.shambapay.clerk.data.Receipt
import ke.shambapay.clerk.data.SyncState
import java.math.BigDecimal
import java.math.RoundingMode

private val Leaf = Color(0xFF1F6F43)
private const val TARE_PER_CRATE = "1.25"

private fun label(slug: String) = slug.split('_').joinToString(" ") { w -> w.replaceFirstChar { it.uppercase() } }

private fun kes(value: BigDecimal) = "KES " + String.format(java.util.Locale.US, "%,.2f", value)

@Composable
fun ShambaPayRoot(vm: AppViewModel = viewModel()) {
    val scheme = if (isSystemInDarkTheme()) darkColorScheme(primary = Color(0xFF7CC79A)) else lightColorScheme(primary = Leaf)
    MaterialTheme(colorScheme = scheme) {
        val session by vm.session.collectAsState()
        val s = session ?: return@MaterialTheme
        if (s.access == null) {
            LoginScreen(vm, s.apiUrl)
        } else {
            val nav = rememberNavController()
            NavHost(nav, startDestination = "home") {
                composable("home") {
                    HomeScreen(vm, s.userName ?: "", s.collectionPoint, onRecord = { nav.navigate("record") },
                        onFixFarmer = { nav.navigate("register?edit=$it") },
                        onOpenDelivery = { nav.navigate("receipt/$it") })
                }
                composable("record?edit={edit}", arguments = listOf(navArgument("edit") { type = NavType.StringType; nullable = true; defaultValue = null })) { entry ->
                    val editing = entry.arguments?.getString("edit")
                    RecordScreen(vm, editing, onDone = { nav.popBackStack() }, onRegister = { nav.navigate("register") },
                        onSaved = {
                            if (editing != null) nav.popBackStack() else nav.navigate("receipt/${it.clientUuid}")
                        })
                }
                composable("receipt/{id}") { entry ->
                    ReceiptScreen(vm, entry.arguments?.getString("id") ?: "", s.userName, s.collectionPoint,
                        onNext = { nav.popBackStack() },
                        onHome = { nav.popBackStack("home", inclusive = false) },
                        onFix = { nav.navigate("record?edit=$it") })
                }
                composable("register?edit={edit}", arguments = listOf(navArgument("edit") { type = NavType.StringType; nullable = true; defaultValue = null })) { entry ->
                    RegisterFarmerScreen(vm, entry.arguments?.getString("edit"), onDone = { nav.popBackStack() })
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
fun LoginScreen(vm: AppViewModel, defaultUrl: String) {
    var url by rememberSaveable { mutableStateOf(defaultUrl) }
    var email by rememberSaveable { mutableStateOf("") }
    var password by rememberSaveable { mutableStateOf("") }
    val busy by vm.busy.collectAsState()
    val host = remember { SnackbarHostState() }
    Messages(vm, host)
    Scaffold(snackbarHost = { SnackbarHost(host) }) { pad ->
        Column(
            Modifier.padding(pad).padding(24.dp).fillMaxSize().verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("ShambaPay Clerk", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.SemiBold)
            Text("Record deliveries with or without signal. They upload when the phone is back online.", style = MaterialTheme.typography.bodyMedium)
            OutlinedTextField(email, { email = it }, label = { Text("Email") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email))
            OutlinedTextField(password, { password = it }, label = { Text("Password") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                visualTransformation = PasswordVisualTransformation(), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password))
            OutlinedTextField(url, { url = it }, label = { Text("Server address") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                supportingText = { Text("Filled in for you. Change it only if your administrator gives you another address.") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri))
            Button(onClick = { vm.login(url, email, password) }, enabled = !busy && email.isNotBlank() && password.isNotBlank(), modifier = Modifier.fillMaxWidth()) {
                Text(if (busy) "Signing in…" else "Sign in")
            }
            if (busy) Text("The first sign-in of the day can take up to a minute while the server wakes up.", style = MaterialTheme.typography.bodySmall)
            Text("Sign in needs a connection once, to download farmers and prices.", style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
fun HomeScreen(
    vm: AppViewModel, name: String, point: String?, onRecord: () -> Unit, onFixFarmer: (String) -> Unit,
    onOpenDelivery: (String) -> Unit,
) {
    val recent by vm.recent.collectAsState()
    val newFarmers by vm.pendingFarmers.collectAsState()
    val unsynced by vm.unsynced.collectAsState()
    val farmers by vm.farmerCount.collectAsState()
    val host = remember { SnackbarHostState() }
    Messages(vm, host)
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Column { Text("Deliveries"); Text("$name · ${point ?: "all points"}", style = MaterialTheme.typography.bodySmall) } },
                actions = {
                    TextButton(onClick = { vm.syncNow() }) { Text("Sync") }
                    TextButton(onClick = { vm.signOut() }) { Text("Sign out") }
                },
            )
        },
        floatingActionButton = { FloatingActionButton(onClick = onRecord) { Text("+", style = MaterialTheme.typography.headlineMedium) } },
        snackbarHost = { SnackbarHost(host) },
    ) { pad ->
        Column(Modifier.padding(pad).fillMaxSize()) {
            Card(Modifier.fillMaxWidth().padding(16.dp)) {
                Row(Modifier.padding(16.dp).fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Column {
                        Text("Waiting to upload", style = MaterialTheme.typography.labelMedium)
                        Text("$unsynced", style = MaterialTheme.typography.headlineMedium)
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        Text("Farmers on phone", style = MaterialTheme.typography.labelMedium)
                        Text("$farmers", style = MaterialTheme.typography.headlineMedium)
                    }
                }
            }
            if (newFarmers.isNotEmpty()) {
                Card(Modifier.fillMaxWidth().padding(horizontal = 16.dp)) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("New farmers not uploaded yet", style = MaterialTheme.typography.labelMedium)
                        newFarmers.forEach { f ->
                            if (f.state == SyncState.ERROR) {
                                Column(Modifier.fillMaxWidth().clickable { onFixFarmer(f.clientUuid) }) {
                                    Text("${f.fullName} · rejected, tap to fix", color = Color(0xFFC62828), fontWeight = FontWeight.Medium)
                                    f.error?.let { Text(it, color = Color(0xFFC62828), style = MaterialTheme.typography.bodySmall) }
                                }
                            } else {
                                Text("${f.fullName} · ${f.phone}", style = MaterialTheme.typography.bodyMedium)
                            }
                        }
                    }
                }
            }
            if (recent.isEmpty()) {
                Text("No deliveries yet. Tap + to record one.", Modifier.padding(16.dp))
            }
            LazyColumn(Modifier.fillMaxSize()) {
                items(recent, key = { it.clientUuid }) { d -> DeliveryRow(d) { onOpenDelivery(d.clientUuid) }; HorizontalDivider() }
            }
        }
    }
}

@Composable
private fun DeliveryRow(d: DeliveryEntity, onClick: () -> Unit) {
    Column(Modifier.fillMaxWidth().clickable(onClick = onClick).padding(horizontal = 16.dp, vertical = 10.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("${d.farmerCode.ifEmpty { "New farmer" }} · ${d.farmerName}", fontWeight = FontWeight.Medium)
            val (text, color) = when (d.state) {
                SyncState.SYNCED -> (d.receiptNo ?: "Uploaded") to Leaf
                SyncState.PENDING -> (if (d.farmerCode.isEmpty()) "Waits for farmer" else "Not uploaded") to Color(0xFFB26A00)
                SyncState.ERROR -> "Rejected, tap to fix" to Color(0xFFC62828)
            }
            Text(text, color = color, style = MaterialTheme.typography.labelLarge)
        }
        val net = BigDecimal(d.grossKg) - BigDecimal(d.tareKg)
        Text("${label(d.variety)} ${label(d.crop)} · ${label(d.grade)} · ${d.netKg ?: net.toPlainString()} kg" + (d.amount?.let { " · ${kes(BigDecimal(it))}" } ?: ""),
            style = MaterialTheme.typography.bodySmall)
        d.error?.takeIf { d.state == SyncState.ERROR }?.let { Text(it, color = Color(0xFFC62828), style = MaterialTheme.typography.bodySmall) }
    }
}

@Composable
fun RecordScreen(vm: AppViewModel, editing: String?, onDone: () -> Unit, onRegister: () -> Unit, onSaved: (DeliveryEntity) -> Unit) {
    val prices by vm.prices.collectAsState()
    val results by vm.farmerResults.collectAsState()
    var query by rememberSaveable { mutableStateOf("") }
    var farmer by remember { mutableStateOf<FarmerEntity?>(null) }
    var crop by rememberSaveable { mutableStateOf("") }
    var variety by rememberSaveable { mutableStateOf("") }
    var grade by rememberSaveable { mutableStateOf("") }
    var crates by rememberSaveable { mutableStateOf("") }
    var gross by rememberSaveable { mutableStateOf("") }
    var tare by rememberSaveable { mutableStateOf("") }
    var dryMatter by rememberSaveable { mutableStateOf("") }
    var maturity by rememberSaveable { mutableStateOf<Boolean?>(null) }
    val host = remember { SnackbarHostState() }
    Messages(vm, host)

    LaunchedEffect(query) { vm.searchFarmers(query) }
    // Coming back from registering a new farmer: record their delivery straight away.
    val justRegistered by vm.selectedFarmer.collectAsState()
    LaunchedEffect(justRegistered) { vm.consumeSelectedFarmer()?.let { farmer = it } }
    // Fixing a rejected delivery: start from what was entered.
    LaunchedEffect(editing) {
        val d = editing?.let { vm.deliveryOnce(it) } ?: return@LaunchedEffect
        farmer = vm.farmerFor(d) ?: FarmerEntity(0, d.farmerCode, d.farmerName, "", 0, "", d.farmerClientUuid)
        crop = d.crop; variety = d.variety; grade = d.grade
        crates = d.crateCount.toString(); gross = d.grossKg; tare = d.tareKg
        dryMatter = d.dryMatterPct ?: ""; maturity = d.maturityPass
    }

    val price: PriceEntity? = prices.firstOrNull { it.crop == crop && it.variety == variety && it.grade == grade }
    val grossKg = gross.toBigDecimalOrNull()
    val tareKg = tare.toBigDecimalOrNull() ?: ((crates.toIntOrNull() ?: 0).toBigDecimal() * BigDecimal(TARE_PER_CRATE))
    val net = grossKg?.subtract(tareKg)?.setScale(2, RoundingMode.HALF_UP)
    val isAvocado = crop == "avocado"
    val dm = dryMatter.toBigDecimalOrNull()
    val valid = farmer != null && price != null && net != null && net > BigDecimal.ZERO && (!isAvocado || (dm != null && maturity != null))

    Scaffold(
        topBar = {
            TopAppBar(title = { Text(if (editing == null) "Record delivery" else "Fix rejected delivery") },
                navigationIcon = { TextButton(onClick = onDone) { Text("Back") } })
        },
        snackbarHost = { SnackbarHost(host) },
    ) { pad ->
        Column(
            Modifier.padding(pad).padding(16.dp).fillMaxSize().verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            val f = farmer
            if (f == null) {
                OutlinedTextField(query, { query = it }, label = { Text("Farmer code, phone or name") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                results.forEach { r ->
                    Text("${r.farmerCode.ifEmpty { "New" }} · ${r.fullName} · ${r.phone}", Modifier.fillMaxWidth().clickable { farmer = r }.padding(vertical = 8.dp))
                }
                if (query.length >= 3 && results.isEmpty()) {
                    Text("No farmer on this phone matches. Register them if they are new.", style = MaterialTheme.typography.bodySmall)
                }
                OutlinedButton(onClick = onRegister, modifier = Modifier.fillMaxWidth()) { Text("Register a new farmer") }
            } else {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("${f.farmerCode.ifEmpty { "New farmer" }} · ${f.fullName}", fontWeight = FontWeight.SemiBold)
                    TextButton(onClick = { farmer = null }) { Text("Change") }
                }
            }

            Text("Crop", style = MaterialTheme.typography.labelLarge)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                prices.map { it.crop }.distinct().forEach { c ->
                    FilterChip(selected = crop == c, onClick = { crop = c; variety = ""; grade = "" }, label = { Text(label(c)) })
                }
            }
            if (crop.isNotEmpty()) {
                Text("Variety", style = MaterialTheme.typography.labelLarge)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    prices.filter { it.crop == crop }.map { it.variety }.distinct().forEach { v ->
                        FilterChip(selected = variety == v, onClick = { variety = v; grade = "" }, label = { Text(label(v).ifEmpty { "Any" }) })
                    }
                }
            }
            if (crop.isNotEmpty()) {
                Text("Grade", style = MaterialTheme.typography.labelLarge)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    prices.filter { it.crop == crop && it.variety == variety }.forEach { p ->
                        FilterChip(selected = grade == p.grade, onClick = { grade = p.grade },
                            label = { Text("${label(p.grade)} · ${p.pricePerKg}") })
                    }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(crates, { crates = it.filter(Char::isDigit) }, label = { Text("Crates") }, singleLine = true,
                    modifier = Modifier.weight(1f), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number))
                OutlinedTextField(gross, { gross = it }, label = { Text("Gross kg") }, singleLine = true,
                    modifier = Modifier.weight(1f), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                OutlinedTextField(tare, { tare = it }, label = { Text("Tare kg") }, singleLine = true, placeholder = { Text(tareKg.toPlainString()) },
                    modifier = Modifier.weight(1f), keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
            }
            if (isAvocado) {
                OutlinedTextField(dryMatter, { dryMatter = it }, label = { Text("Dry matter %") }, singleLine = true, modifier = Modifier.fillMaxWidth(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = maturity == true, onClick = { maturity = true }, label = { Text("Maturity pass") })
                    FilterChip(selected = maturity == false, onClick = { maturity = false }, label = { Text("Maturity fail") })
                }
            }
            if (net != null && price != null) {
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp)) {
                        Text("Net ${net.toPlainString()} kg")
                        Text("Estimate ${kes(net * BigDecimal(price.pricePerKg))}", fontWeight = FontWeight.SemiBold)
                        Text("The server confirms the price and amount when it uploads.", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
            Spacer(Modifier.height(4.dp))
            Button(
                onClick = {
                    val ff = farmer ?: return@Button
                    val pp = price ?: return@Button
                    vm.save(ff, pp, crates.toIntOrNull() ?: 0, grossKg!!, tareKg, if (isAvocado) dm else null, if (isAvocado) maturity else null,
                        editing = editing) { saved ->
                        farmer = null; query = ""; gross = ""; tare = ""; crates = ""; dryMatter = ""; maturity = null
                        onSaved(saved)
                    }
                },
                enabled = valid,
                modifier = Modifier.fillMaxWidth(),
            ) { Text(if (editing == null) "Save delivery" else "Save and upload again") }
            OutlinedButton(onClick = onDone, modifier = Modifier.fillMaxWidth()) { Text("Done") }
        }
    }
}

@Composable
fun RegisterFarmerScreen(vm: AppViewModel, editing: String?, onDone: () -> Unit) {
    var form by remember { mutableStateOf(FarmerForm()) }
    var showErrors by rememberSaveable { mutableStateOf(false) }
    var rejected by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(editing) {
        if (editing != null) vm.pendingFarmer(editing)?.let { form = FarmerForm.from(it); rejected = it.error }
    }
    val errors = form.errors()
    val host = remember { SnackbarHostState() }
    Messages(vm, host)

    @Composable
    fun field(label: String, key: String, value: String, keyboard: KeyboardType = KeyboardType.Text, onChange: (String) -> Unit) {
        val err = errors[key]?.takeIf { showErrors }
        OutlinedTextField(value, onChange, label = { Text(label) }, singleLine = true, modifier = Modifier.fillMaxWidth(),
            isError = err != null, supportingText = if (err != null) { { Text(err) } } else null,
            keyboardOptions = KeyboardOptions(keyboardType = keyboard))
    }

    Scaffold(
        topBar = {
            TopAppBar(title = { Text(if (editing == null) "Register farmer" else "Fix registration") },
                navigationIcon = { TextButton(onClick = onDone) { Text("Back") } })
        },
        snackbarHost = { SnackbarHost(host) },
    ) { pad ->
        Column(
            Modifier.padding(pad).padding(16.dp).fillMaxSize().verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            rejected?.let { Text("The server rejected this registration: $it", color = Color(0xFFC62828)) }
            Text("Works without signal. The farmer gets a code when the phone uploads.", style = MaterialTheme.typography.bodySmall)
            field("Full name", "fullName", form.fullName) { form = form.copy(fullName = it) }
            field("National ID", "nationalId", form.nationalId, KeyboardType.Number) { form = form.copy(nationalId = it) }
            field("M-Pesa phone", "phone", form.phone, KeyboardType.Phone) { form = form.copy(phone = it) }
            field("Village", "village", form.village) { form = form.copy(village = it) }
            field("Ward", "ward", form.ward) { form = form.copy(ward = it) }
            field("County", "county", form.county) { form = form.copy(county = it) }
            field("Farm size (acres)", "farmSizeAcres", form.farmSizeAcres, KeyboardType.Decimal) { form = form.copy(farmSizeAcres = it) }
            field("Crops, separated by commas", "crops", form.crops) { form = form.copy(crops = it) }
            field("Group or cooperative", "groupName", form.groupName) { form = form.copy(groupName = it) }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(checked = form.consentData, onCheckedChange = { form = form.copy(consentData = it) })
                Text("The farmer agrees that the business keeps their details and delivery records to pay them (required).",
                    style = MaterialTheme.typography.bodySmall, color = if (showErrors && !form.consentData) Color(0xFFC62828) else Color.Unspecified)
            }
            Text("SMS language", style = MaterialTheme.typography.labelLarge)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(selected = form.language == "en", onClick = { form = form.copy(language = "en") }, label = { Text("English") })
                FilterChip(selected = form.language == "sw", onClick = { form = form.copy(language = "sw") }, label = { Text("Kiswahili") })
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(checked = form.consentSms, onCheckedChange = { form = form.copy(consentSms = it) })
                Text("The farmer agrees to receive SMS receipts and payment statements.", style = MaterialTheme.typography.bodySmall)
            }
            Button(
                onClick = {
                    showErrors = true
                    if (errors.isEmpty()) vm.registerFarmer(form, editing) { onDone() }
                },
                modifier = Modifier.fillMaxWidth(),
            ) { Text(if (editing == null) "Save and record delivery" else "Save and upload again") }
        }
    }
}

@Composable
fun ReceiptScreen(
    vm: AppViewModel, clientUuid: String, clerk: String?, point: String?, onNext: () -> Unit, onHome: () -> Unit,
    onFix: (String) -> Unit,
) {
    var confirmDelete by remember { mutableStateOf(false) }
    val delivery by remember(clientUuid) { vm.delivery(clientUuid) }.collectAsState(initial = null)
    val d = delivery
    var phone by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(d?.farmerCode, d?.farmerClientUuid) { if (d != null) phone = vm.farmerPhone(d) }
    val context = LocalContext.current
    val text = d?.let { Receipt.text(it, clerk, point) } ?: ""

    Scaffold(topBar = { TopAppBar(title = { Text("Receipt") }, navigationIcon = { TextButton(onClick = onHome) { Text("Home") } }) }) { pad ->
        Column(
            Modifier.padding(pad).padding(16.dp).fillMaxSize().verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (d == null) {
                Text("Loading…")
                return@Column
            }
            if (d.state == SyncState.ERROR) {
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("The server rejected this delivery", color = Color(0xFFC62828), fontWeight = FontWeight.SemiBold)
                        Text(d.error ?: "No reason given.", style = MaterialTheme.typography.bodyMedium)
                        Text("Fix the entry and it uploads again, or delete it if it should not be recorded.",
                            style = MaterialTheme.typography.bodySmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(onClick = { onFix(d.clientUuid) }) { Text("Fix and upload again") }
                            OutlinedButton(onClick = { confirmDelete = true }) { Text("Delete") }
                        }
                    }
                }
            }
            Card(Modifier.fillMaxWidth()) { Text(text, Modifier.padding(16.dp), style = MaterialTheme.typography.bodyMedium) }
            if (d.receiptNo == null) {
                Text("Show this to the farmer now. The official SMS receipt with the receipt number follows when the phone uploads.",
                    style = MaterialTheme.typography.bodySmall)
            }
            Button(
                onClick = {
                    val to = phone?.let { "+$it" } ?: ""
                    val intent = Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:$to")).putExtra("sms_body", text)
                    runCatching { context.startActivity(intent) }
                },
                modifier = Modifier.fillMaxWidth(),
            ) { Text(if (phone != null) "Send by SMS to +$phone" else "Send by SMS") }
            OutlinedButton(
                onClick = {
                    val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
                    runCatching { context.startActivity(Intent.createChooser(send, "Share receipt")) }
                },
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Share or print") }
            Button(onClick = onNext, modifier = Modifier.fillMaxWidth()) { Text("Next delivery") }
        }
    }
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
