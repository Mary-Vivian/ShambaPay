@file:OptIn(ExperimentalLayoutApi::class)

package ke.shambapay.clerk.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import ke.shambapay.clerk.data.DeliveryEntity
import ke.shambapay.clerk.data.FarmerEntity
import ke.shambapay.clerk.data.FarmerForm
import ke.shambapay.clerk.data.PriceEntity
import ke.shambapay.clerk.data.SyncState
import java.math.BigDecimal
import java.math.RoundingMode

private const val TARE_PER_CRATE = "1.25"

/** Full-screen form with a back button, scrolling content and an optional bar pinned above the keyboard. */
@Composable
fun FormScaffold(
    kicker: String,
    title: String,
    onBack: () -> Unit,
    snackbar: SnackbarHostState? = null,
    bottom: (@Composable ColumnScope.() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    Scaffold(
        containerColor = Palette.Canvas,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            Row(
                Modifier.fillMaxWidth().background(Palette.Canvas).statusBarsPadding().padding(start = 16.dp, end = 20.dp, top = 8.dp, bottom = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                RoundIconButton(Icons.AutoMirrored.Filled.ArrowBack, "Back", onBack)
                Spacer(Modifier.width(12.dp))
                Column {
                    Text(kicker, style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
                    Text(title, style = MaterialTheme.typography.titleLarge, color = Palette.Ink)
                }
            }
        },
        bottomBar = {
            if (bottom != null) {
                Column(Modifier.fillMaxWidth().background(Color.White)) {
                    HorizontalDivider(color = Palette.Line)
                    Column(Modifier.navigationBarsPadding().imePadding().padding(horizontal = 20.dp, vertical = 12.dp), content = bottom)
                }
            }
        },
        snackbarHost = { if (snackbar != null) SnackbarHost(snackbar) },
    ) { pad ->
        Column(
            Modifier.padding(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            content()
            Spacer(Modifier.height(12.dp).navigationBarsPadding())
        }
    }
}

@Composable
fun StepCard(number: Int, title: String, done: Boolean, content: @Composable ColumnScope.() -> Unit) {
    AppCard(Modifier.fillMaxWidth()) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.size(28.dp).clip(CircleShape).background(if (done) Palette.Leaf600 else Palette.Leaf100),
                contentAlignment = Alignment.Center,
            ) {
                if (done) Icon(Icons.Filled.Check, null, tint = Color.White, modifier = Modifier.size(16.dp))
                else Text("$number", style = MaterialTheme.typography.labelLarge, color = Palette.Leaf700)
            }
            Spacer(Modifier.width(10.dp))
            Text(title, style = MaterialTheme.typography.titleMedium, color = Palette.Ink)
        }
        Spacer(Modifier.height(12.dp))
        content()
    }
}

@Composable
private fun FieldLabel(text: String) {
    Text(text, style = MaterialTheme.typography.labelLarge, color = Palette.Muted, modifier = Modifier.padding(top = 4.dp, bottom = 6.dp))
}

// ---------------------------------------------------------------- Record delivery

/** What the form starts from: a rejected delivery being fixed, or a sample in screenshots. */
data class RecordDraft(
    val farmer: FarmerEntity? = null,
    val crop: String = "",
    val variety: String = "",
    val grade: String = "",
    val crates: String = "",
    val gross: String = "",
    val tare: String = "",
    val dryMatter: String = "",
    val maturity: Boolean? = null,
)

data class RecordInput(
    val farmer: FarmerEntity,
    val price: PriceEntity,
    val crates: Int,
    val gross: BigDecimal,
    val tare: BigDecimal,
    val dryMatter: BigDecimal?,
    val maturity: Boolean?,
)

@Composable
fun RecordContent(
    editing: Boolean,
    prices: List<PriceEntity>,
    results: List<FarmerEntity>,
    onQuery: (String) -> Unit,
    draft: RecordDraft?,
    pickedFarmer: FarmerEntity?,
    onBack: () -> Unit,
    onRegister: () -> Unit,
    onSave: (RecordInput, reset: () -> Unit) -> Unit,
    snackbar: SnackbarHostState? = null,
) {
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

    LaunchedEffect(query) { onQuery(query) }
    LaunchedEffect(pickedFarmer) { if (pickedFarmer != null) farmer = pickedFarmer }
    LaunchedEffect(draft) {
        val d = draft ?: return@LaunchedEffect
        farmer = d.farmer; crop = d.crop; variety = d.variety; grade = d.grade
        crates = d.crates; gross = d.gross; tare = d.tare; dryMatter = d.dryMatter; maturity = d.maturity
    }

    val price: PriceEntity? = prices.firstOrNull { it.crop == crop && it.variety == variety && it.grade == grade }
    val grossKg = gross.toBigDecimalOrNull()
    val tareKg = tare.toBigDecimalOrNull() ?: ((crates.toIntOrNull() ?: 0).toBigDecimal() * BigDecimal(TARE_PER_CRATE))
    val net = grossKg?.subtract(tareKg)?.setScale(2, RoundingMode.HALF_UP)
    val isAvocado = crop == "avocado"
    val dm = dryMatter.toBigDecimalOrNull()
    val weighed = net != null && net > BigDecimal.ZERO
    val qualityDone = !isAvocado || (dm != null && maturity != null)
    val valid = farmer != null && price != null && weighed && qualityDone
    val missing = when {
        farmer == null -> "Pick the farmer to save."
        price == null -> "Pick the produce, variety and grade to save."
        !weighed -> "Type the gross weight to save."
        !qualityDone -> "Add the dry matter % and the maturity test to save."
        else -> null
    }

    FormScaffold(
        kicker = if (editing) "The server rejected this delivery" else "Works without signal",
        title = if (editing) "Fix delivery" else "Record delivery",
        onBack = onBack, snackbar = snackbar,
        bottom = {
            if (net != null && price != null && weighed) {
                Row(Modifier.fillMaxWidth().padding(bottom = 10.dp)) {
                    Column(Modifier.weight(1f)) {
                        Text("Net weight", style = MaterialTheme.typography.labelMedium, color = Palette.Muted)
                        Text("${kg(net)} kg", style = MaterialTheme.typography.titleLarge, color = Palette.Ink)
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        Text("Estimate", style = MaterialTheme.typography.labelMedium, color = Palette.Muted)
                        Text(kes(net * BigDecimal(price.pricePerKg)), style = MaterialTheme.typography.titleLarge, color = Palette.Leaf700)
                    }
                }
            }
            if (missing != null) {
                Text(missing, style = MaterialTheme.typography.bodySmall,
                    color = if (weighed && price != null) Palette.Amber else Palette.Muted, modifier = Modifier.padding(bottom = 10.dp))
            }
            PrimaryButton(
                if (editing) "Save and upload again" else "Save delivery",
                onClick = {
                    val f = farmer ?: return@PrimaryButton
                    val p = price ?: return@PrimaryButton
                    val g = grossKg ?: return@PrimaryButton
                    onSave(RecordInput(f, p, crates.toIntOrNull() ?: 0, g, tareKg, if (isAvocado) dm else null, if (isAvocado) maturity else null)) {
                        farmer = null; query = ""; gross = ""; tare = ""; crates = ""; dryMatter = ""; maturity = null
                    }
                },
                enabled = valid, icon = Icons.Filled.Check,
            )
        },
    ) {
        val f = farmer
        StepCard(1, "Farmer", f != null) {
            if (f == null) {
                AppTextField(query, { query = it }, "Farmer code, phone or name", leading = Icons.Filled.Search)
                results.take(6).forEach { r ->
                    Row(
                        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable { farmer = r }.padding(vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Avatar(r.fullName, 38.dp)
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text(r.fullName, style = MaterialTheme.typography.bodyLarge, color = Palette.Ink, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Text("${r.farmerCode.ifEmpty { "New" }} · ${phoneLabel(r.phone)}", style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
                        }
                    }
                }
                if (query.length >= 3 && results.isEmpty()) {
                    Text("No farmer on this phone matches. Register them if they are new.", style = MaterialTheme.typography.bodySmall,
                        color = Palette.Muted, modifier = Modifier.padding(top = 8.dp))
                }
                Spacer(Modifier.height(10.dp))
                SecondaryButton("Register a new farmer", onRegister, icon = Icons.Filled.Person)
            } else {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Avatar(f.fullName, 48.dp)
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text(f.fullName, style = MaterialTheme.typography.titleMedium, color = Palette.Ink)
                        Text("${f.farmerCode.ifEmpty { "New farmer" }}${if (f.phone.isNotEmpty()) " · " + phoneLabel(f.phone) else ""}",
                            style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
                    }
                    if (!editing || f.farmerCode.isNotEmpty()) {
                        Text("Change", color = Palette.Leaf600, fontWeight = FontWeight.SemiBold,
                            modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable { farmer = null }.padding(6.dp))
                    }
                }
            }
        }

        StepCard(2, "Produce", price != null) {
            if (prices.isEmpty()) {
                Text("No prices on this phone. The owner sets them in the web app; tap Sync on the home screen to download them.",
                    style = MaterialTheme.typography.bodySmall, color = Palette.Amber)
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                prices.map { it.crop }.distinct().forEach { c ->
                    CropTile(c, crop == c) { crop = c; variety = ""; grade = "" }
                }
            }
            if (crop.isNotEmpty()) {
                val varieties = prices.filter { it.crop == crop }.map { it.variety }.distinct()
                if (varieties.size > 1 || varieties.firstOrNull()?.isNotEmpty() == true) {
                    FieldLabel("Variety")
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        varieties.forEach { v -> Pill(label(v).ifEmpty { "Any" }, variety == v) { variety = v; grade = "" } }
                    }
                } else if (variety != varieties.firstOrNull()) {
                    LaunchedEffect(crop) { variety = varieties.firstOrNull() ?: "" }
                }
                FieldLabel("Grade")
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    prices.filter { it.crop == crop && it.variety == variety }.forEach { p ->
                        Pill("${label(p.grade)} · KES ${pricePerKg(p.pricePerKg)}", grade == p.grade) { grade = p.grade }
                    }
                }
            }
        }

        StepCard(3, if (isAvocado) "Weight and quality" else "Weight", weighed && qualityDone) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                AppTextField(crates, { crates = it.filter(Char::isDigit) }, "Crates", Modifier.weight(1f), KeyboardType.Number)
                AppTextField(gross, { gross = it }, "Gross kg", Modifier.weight(1f), KeyboardType.Decimal)
                AppTextField(tare, { tare = it }, "Tare kg", Modifier.weight(1f), KeyboardType.Decimal, placeholder = tareKg.toPlainString())
            }
            val crateCount = crates.toIntOrNull() ?: 0
            Text(
                if (tare.isBlank() && crateCount > 0) "Tare ${kg(tareKg)} kg: $TARE_PER_CRATE kg for each of $crateCount crates. Type a tare to change it."
                else "Tare is $TARE_PER_CRATE kg per crate unless you type it.",
                style = MaterialTheme.typography.bodySmall, color = Palette.Muted,
            )
            if (isAvocado) {
                Spacer(Modifier.height(10.dp))
                AppTextField(dryMatter, { dryMatter = it }, "Dry matter %", keyboard = KeyboardType.Decimal)
                FieldLabel("Maturity test")
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Pill("Pass", maturity == true) { maturity = true }
                    Pill("Fail", maturity == false) { maturity = false }
                }
            }
        }
        if (net != null && price != null && weighed) {
            Text("The server confirms the price and amount when the delivery uploads.", style = MaterialTheme.typography.bodySmall,
                color = Palette.Muted, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
        }
    }
}

@Composable
private fun CropTile(crop: String, selected: Boolean, onClick: () -> Unit) {
    val shape = RoundedCornerShape(16.dp)
    Column(
        Modifier.width(92.dp).clip(shape).background(if (selected) Palette.Leaf50 else Color.White)
            .border(if (selected) 2.dp else 1.dp, if (selected) Palette.Leaf600 else Palette.Line, shape)
            .clickable(onClick = onClick).padding(10.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        CropBadge(crop, 44.dp)
        Spacer(Modifier.height(6.dp))
        Text(label(crop), style = MaterialTheme.typography.labelLarge, color = Palette.Ink, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

// ---------------------------------------------------------------- Register farmer

@Composable
fun RegisterContent(
    editing: Boolean,
    initial: FarmerForm?,
    rejected: String?,
    onBack: () -> Unit,
    onSave: (FarmerForm) -> Unit,
    snackbar: SnackbarHostState? = null,
    showErrorsAtStart: Boolean = false,
) {
    var form by remember { mutableStateOf(FarmerForm()) }
    var showErrors by rememberSaveable { mutableStateOf(showErrorsAtStart) }
    LaunchedEffect(initial) { if (initial != null) form = initial }
    val errors = form.errors()
    fun err(key: String) = errors[key]?.takeIf { showErrors }

    FormScaffold(
        kicker = if (editing) "The server rejected this registration" else "Works without signal",
        title = if (editing) "Fix registration" else "Register farmer",
        onBack = onBack, snackbar = snackbar,
        bottom = {
            PrimaryButton(
                if (editing) "Save and upload again" else "Save and record delivery",
                onClick = {
                    showErrors = true
                    if (errors.isEmpty()) onSave(form)
                },
                icon = Icons.Filled.Check,
            )
        },
    ) {
        if (rejected != null) {
            AppCard(Modifier.fillMaxWidth(), color = Palette.RedBg) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Filled.Warning, null, tint = Palette.Red)
                    Spacer(Modifier.width(8.dp))
                    Text("Not accepted by the server", style = MaterialTheme.typography.titleSmall, color = Palette.Red)
                }
                Spacer(Modifier.height(4.dp))
                Text(rejected, style = MaterialTheme.typography.bodyMedium, color = Palette.Ink)
            }
        } else {
            Text("The farmer gets a farmer code and an SMS when the phone uploads.", style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
        }
        AppCard(Modifier.fillMaxWidth()) {
            Text("Farmer", style = MaterialTheme.typography.titleMedium, color = Palette.Ink)
            Spacer(Modifier.height(8.dp))
            AppTextField(form.fullName, { form = form.copy(fullName = it) }, "Full name", error = err("fullName"))
            AppTextField(form.nationalId, { form = form.copy(nationalId = it) }, "National ID", keyboard = KeyboardType.Number, error = err("nationalId"))
            AppTextField(form.phone, { form = form.copy(phone = it) }, "M-Pesa phone", keyboard = KeyboardType.Phone, error = err("phone"),
                placeholder = "0712 345 678")
        }
        AppCard(Modifier.fillMaxWidth()) {
            Text("Where they farm", style = MaterialTheme.typography.titleMedium, color = Palette.Ink)
            Spacer(Modifier.height(8.dp))
            AppTextField(form.village, { form = form.copy(village = it) }, "Village")
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                AppTextField(form.ward, { form = form.copy(ward = it) }, "Ward", Modifier.weight(1f))
                AppTextField(form.county, { form = form.copy(county = it) }, "County", Modifier.weight(1f), error = err("county"))
            }
        }
        AppCard(Modifier.fillMaxWidth()) {
            Text("Farm", style = MaterialTheme.typography.titleMedium, color = Palette.Ink)
            Spacer(Modifier.height(8.dp))
            AppTextField(form.farmSizeAcres, { form = form.copy(farmSizeAcres = it) }, "Farm size (acres)", keyboard = KeyboardType.Decimal,
                error = err("farmSizeAcres"))
            AppTextField(form.crops, { form = form.copy(crops = it) }, "Crops, separated by commas", placeholder = "avocado, mango")
            AppTextField(form.groupName, { form = form.copy(groupName = it) }, "Group or cooperative")
        }
        AppCard(Modifier.fillMaxWidth()) {
            Text("Consent and SMS", style = MaterialTheme.typography.titleMedium, color = Palette.Ink)
            Spacer(Modifier.height(4.dp))
            ConsentRow(form.consentData, { form = form.copy(consentData = it) },
                "The farmer agrees that the business keeps their details and delivery records to pay them (required).",
                missing = showErrors && !form.consentData)
            ConsentRow(form.consentSms, { form = form.copy(consentSms = it) }, "The farmer agrees to receive SMS receipts and payment statements.")
            FieldLabel("SMS language")
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Pill("English", form.language == "en") { form = form.copy(language = "en") }
                Pill("Kiswahili", form.language == "sw") { form = form.copy(language = "sw") }
            }
        }
    }
}

@Composable
private fun ConsentRow(checked: Boolean, onChange: (Boolean) -> Unit, text: String, missing: Boolean = false) {
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable { onChange(!checked) }, verticalAlignment = Alignment.CenterVertically) {
        Checkbox(checked = checked, onCheckedChange = onChange, colors = CheckboxDefaults.colors(checkedColor = Palette.Leaf700))
        Text(text, style = MaterialTheme.typography.bodySmall, color = if (missing) Palette.Red else Palette.Ink)
    }
}

// ---------------------------------------------------------------- Receipt

@Composable
fun ReceiptContent(
    d: DeliveryEntity?,
    text: String,
    phone: String?,
    onSms: () -> Unit,
    onShare: () -> Unit,
    onNext: () -> Unit,
    onHome: () -> Unit,
    onFix: () -> Unit,
    onDelete: () -> Unit,
) {
    FormScaffold(kicker = "Show the farmer", title = "Receipt", onBack = onHome) {
        if (d == null) {
            Text("Loading…", color = Palette.Muted)
            return@FormScaffold
        }
        val (circle, iconTint, icon) = when (d.state) {
            SyncState.SYNCED -> Triple(Palette.Leaf100, Palette.Leaf700, Icons.Filled.Check)
            SyncState.PENDING -> Triple(Palette.AmberBg, Palette.Amber, Icons.Filled.Refresh)
            SyncState.ERROR -> Triple(Palette.RedBg, Palette.Red, Icons.Filled.Warning)
        }
        AppCard(Modifier.fillMaxWidth(), padding = 22.dp) {
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                Box(Modifier.size(64.dp).clip(CircleShape).background(circle), contentAlignment = Alignment.Center) {
                    Icon(icon, null, tint = iconTint, modifier = Modifier.size(32.dp))
                }
                Spacer(Modifier.height(12.dp))
                Text(
                    when (d.state) {
                        SyncState.SYNCED -> "Uploaded"
                        SyncState.PENDING -> "Saved on this phone"
                        SyncState.ERROR -> "Rejected by the server"
                    },
                    style = MaterialTheme.typography.headlineSmall, color = Palette.Ink,
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    when (d.state) {
                        SyncState.SYNCED -> "Receipt ${d.receiptNo ?: ""}. The farmer also gets the official SMS receipt."
                        SyncState.PENDING -> "Show this to the farmer now. The SMS receipt with its number follows when the phone uploads."
                        SyncState.ERROR -> d.error ?: "No reason given."
                    },
                    style = MaterialTheme.typography.bodyMedium, color = if (d.state == SyncState.ERROR) Palette.Red else Palette.Muted,
                    textAlign = TextAlign.Center,
                )
                Spacer(Modifier.height(14.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    CropBadge(d.crop, 44.dp)
                    Column {
                        Text(d.farmerName, style = MaterialTheme.typography.titleMedium, color = Palette.Ink)
                        Text("${kg(d.net())} kg · ${produce(d.crop, d.variety)} · ${label(d.grade)}", style = MaterialTheme.typography.bodySmall,
                            color = Palette.Muted)
                    }
                }
            }
        }
        if (d.state == SyncState.ERROR) {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                PrimaryButton("Fix", onFix, Modifier.weight(1f), icon = Icons.Filled.Edit)
                SecondaryButton("Delete", onDelete, Modifier.weight(1f), icon = Icons.Filled.Delete, danger = true)
            }
        }
        AppCard(Modifier.fillMaxWidth(), color = Palette.Leaf50) {
            Text(text, style = MaterialTheme.typography.bodySmall, fontFamily = FontFamily.Monospace, color = Palette.Ink)
        }
        PrimaryButton(if (phone != null) "Send by SMS to ${phoneLabel(phone)}" else "Send by SMS", onSms, icon = Icons.AutoMirrored.Filled.Send)
        SecondaryButton("Share or print", onShare, icon = Icons.Filled.Share)
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            SecondaryButton("Next delivery", onNext, Modifier.weight(1f), icon = Icons.Filled.Add)
            SecondaryButton("Home", onHome, Modifier.weight(1f), icon = Icons.Filled.Home)
        }
    }
}

// ---------------------------------------------------------------- Sign in

@Composable
fun LoginContent(defaultUrl: String, busy: Boolean, photoUrl: String?, onLogin: (url: String, email: String, password: String) -> Unit, snackbar: SnackbarHostState? = null) {
    var url by rememberSaveable { mutableStateOf(defaultUrl) }
    var email by rememberSaveable { mutableStateOf("") }
    var password by rememberSaveable { mutableStateOf("") }
    var showServer by rememberSaveable { mutableStateOf(false) }
    Scaffold(containerColor = Palette.Canvas, contentWindowInsets = WindowInsets(0, 0, 0, 0), snackbarHost = { if (snackbar != null) SnackbarHost(snackbar) }) { pad ->
        Box(Modifier.padding(pad).fillMaxSize()) {
            HeroPhoto(photoUrl, Modifier.fillMaxWidth().height(340.dp), RectangleShape) {
                Column(Modifier.fillMaxSize().statusBarsPadding().padding(start = 24.dp, end = 24.dp, top = 16.dp, bottom = 48.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(40.dp).clip(CircleShape).background(Palette.Leaf600), contentAlignment = Alignment.Center) {
                            Text("SP", color = Color.White, fontWeight = FontWeight.Bold)
                        }
                        Spacer(Modifier.width(10.dp))
                        Text("ShambaPay Clerk", style = MaterialTheme.typography.titleLarge, color = Color.White)
                    }
                    Spacer(Modifier.weight(1f))
                    Text("Record every kilo,\neven without signal.", style = MaterialTheme.typography.headlineMedium, color = Color.White)
                    Spacer(Modifier.height(6.dp))
                    Text("Deliveries save on the phone and upload when the network returns.", style = MaterialTheme.typography.bodyMedium,
                        color = Color.White.copy(alpha = 0.85f))
                }
            }
            Column(
                Modifier.padding(top = 310.dp).fillMaxSize().clip(RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp)).background(Palette.Canvas)
                    .verticalScroll(rememberScrollState()).imePadding().navigationBarsPadding().padding(24.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text("Sign in", style = MaterialTheme.typography.headlineSmall, color = Palette.Ink)
                Text("Use the email and password of your ShambaPay account. Owners and clerks can use the phone app.",
                    style = MaterialTheme.typography.bodyMedium, color = Palette.Muted)
                AppTextField(email, { email = it }, "Email", keyboard = KeyboardType.Email, leading = Icons.Filled.Email)
                AppTextField(password, { password = it }, "Password", keyboard = KeyboardType.Password, visual = PasswordVisualTransformation(),
                    leading = Icons.Filled.Lock)
                PrimaryButton(if (busy) "Signing in…" else "Sign in", { onLogin(url, email, password) },
                    enabled = !busy && email.isNotBlank() && password.isNotBlank())
                if (busy) {
                    Text("The first sign-in of the day can take up to a minute while the server wakes up.",
                        style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
                }
                Text(if (showServer) "Hide server settings" else "Server settings", color = Palette.Leaf600, fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable { showServer = !showServer }.padding(vertical = 6.dp))
                if (showServer) {
                    AppTextField(url, { url = it }, "Server address", keyboard = KeyboardType.Uri,
                        supporting = "Filled in for you. Change it only if your administrator gives you another address.")
                }
                Text("Sign in needs a connection once, to download farmers and prices.", style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
            }
        }
    }
}
