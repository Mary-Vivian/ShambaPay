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
import androidx.compose.material3.Button
import androidx.compose.material3.Card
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
import androidx.compose.ui.Alignment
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
import ke.shambapay.clerk.data.DeliveryEntity
import ke.shambapay.clerk.data.FarmerEntity
import ke.shambapay.clerk.data.PriceEntity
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
                composable("home") { HomeScreen(vm, s.userName ?: "", s.collectionPoint, onRecord = { nav.navigate("record") }) }
                composable("record") { RecordScreen(vm, onDone = { nav.popBackStack() }) }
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
                supportingText = { Text("Ask your administrator. The emulator default reaches a laptop at 10.0.2.2.") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri))
            Button(onClick = { vm.login(url, email, password) }, enabled = !busy && email.isNotBlank() && password.isNotBlank(), modifier = Modifier.fillMaxWidth()) {
                Text(if (busy) "Signing in…" else "Sign in")
            }
            Text("Sign in needs a connection once, to download farmers and prices.", style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
fun HomeScreen(vm: AppViewModel, name: String, point: String?, onRecord: () -> Unit) {
    val recent by vm.recent.collectAsState()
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
            if (recent.isEmpty()) {
                Text("No deliveries yet. Tap + to record one.", Modifier.padding(16.dp))
            }
            LazyColumn(Modifier.fillMaxSize()) {
                items(recent, key = { it.clientUuid }) { d -> DeliveryRow(d); HorizontalDivider() }
            }
        }
    }
}

@Composable
private fun DeliveryRow(d: DeliveryEntity) {
    Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("${d.farmerCode} · ${d.farmerName}", fontWeight = FontWeight.Medium)
            val (text, color) = when (d.state) {
                SyncState.SYNCED -> (d.receiptNo ?: "Uploaded") to Leaf
                SyncState.PENDING -> "Not uploaded" to Color(0xFFB26A00)
                SyncState.ERROR -> "Rejected" to Color(0xFFC62828)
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
fun RecordScreen(vm: AppViewModel, onDone: () -> Unit) {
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

    val price: PriceEntity? = prices.firstOrNull { it.crop == crop && it.variety == variety && it.grade == grade }
    val grossKg = gross.toBigDecimalOrNull()
    val tareKg = tare.toBigDecimalOrNull() ?: ((crates.toIntOrNull() ?: 0).toBigDecimal() * BigDecimal(TARE_PER_CRATE))
    val net = grossKg?.subtract(tareKg)?.setScale(2, RoundingMode.HALF_UP)
    val isAvocado = crop == "avocado"
    val dm = dryMatter.toBigDecimalOrNull()
    val valid = farmer != null && price != null && net != null && net > BigDecimal.ZERO && (!isAvocado || (dm != null && maturity != null))

    Scaffold(
        topBar = { TopAppBar(title = { Text("Record delivery") }, navigationIcon = { TextButton(onClick = onDone) { Text("Back") } }) },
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
                    Text("${r.farmerCode} · ${r.fullName} · ${r.phone}", Modifier.fillMaxWidth().clickable { farmer = r }.padding(vertical = 8.dp))
                }
            } else {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text("${f.farmerCode} · ${f.fullName}", fontWeight = FontWeight.SemiBold)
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
                    vm.save(ff, pp, crates.toIntOrNull() ?: 0, grossKg!!, tareKg, if (isAvocado) dm else null, if (isAvocado) maturity else null) {
                        farmer = null; query = ""; gross = ""; tare = ""; crates = ""; dryMatter = ""; maturity = null
                    }
                },
                enabled = valid,
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Save delivery") }
            OutlinedButton(onClick = onDone, modifier = Modifier.fillMaxWidth()) { Text("Done") }
        }
    }
}
