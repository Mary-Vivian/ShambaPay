package ke.shambapay.clerk.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import ke.shambapay.clerk.data.CollectionPointDto
import ke.shambapay.clerk.data.DeliveryEntity
import ke.shambapay.clerk.data.FarmerEntity
import ke.shambapay.clerk.data.PendingFarmerEntity
import ke.shambapay.clerk.data.PriceEntity
import ke.shambapay.clerk.data.SyncState
import java.math.BigDecimal

enum class Tab(val title: String, val icon: ImageVector) {
    Home("Home", Icons.Filled.Home),
    Deliveries("Deliveries", Icons.AutoMirrored.Filled.List),
    Farmers("Farmers", Icons.Filled.Person),
    Prices("Prices", Icons.Filled.ShoppingCart),
    Account("Account", Icons.Filled.AccountCircle),
}

/** Bottom menu and floating button around the five main tabs. */
@Composable
fun TabFrame(
    tab: Tab,
    onTab: (Tab) -> Unit,
    snackbar: SnackbarHostState? = null,
    fab: @Composable () -> Unit = {},
    content: @Composable () -> Unit,
) {
    Scaffold(
        containerColor = Palette.Canvas,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        bottomBar = {
            Column {
                HorizontalDivider(color = Palette.Line)
                NavigationBar(containerColor = Color.White, tonalElevation = 0.dp) {
                    Tab.entries.forEach { t ->
                        NavigationBarItem(
                            selected = t == tab, onClick = { onTab(t) },
                            icon = { Icon(t.icon, null) }, label = { Text(t.title, maxLines = 1) },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = Palette.Leaf700, selectedTextColor = Palette.Leaf700, indicatorColor = Palette.Leaf100,
                                unselectedIconColor = Palette.Muted, unselectedTextColor = Palette.Muted,
                            ),
                        )
                    }
                }
            }
        },
        floatingActionButton = fab,
        snackbarHost = { if (snackbar != null) SnackbarHost(snackbar) },
    ) { pad ->
        Box(Modifier.padding(pad).fillMaxSize()) { content() }
    }
}

@Composable
fun RecordFab(text: String, onClick: () -> Unit) {
    ExtendedFloatingActionButton(
        text = { Text(text, fontWeight = FontWeight.SemiBold) }, icon = { Icon(Icons.Filled.Add, null) }, onClick = onClick,
        containerColor = Palette.Leaf700, contentColor = Color.White, shape = RoundedCornerShape(18.dp),
    )
}

// ---------------------------------------------------------------- Home

data class HomeUi(
    val name: String,
    val point: String?,
    val needsPoint: Boolean,
    val today: List<DeliveryEntity>,
    val recent: List<DeliveryEntity>,
    val unsynced: Int,
    val farmersOnPhone: Int,
    val newFarmers: List<PendingFarmerEntity>,
    val prices: List<PriceEntity>,
) {
    val rejected get() = recent.count { it.state == SyncState.ERROR }
    val todayKg: BigDecimal get() = today.fold(BigDecimal.ZERO) { acc, d -> acc + d.net() }
}

class HomeActions(
    val onRecord: () -> Unit = {},
    val onRegister: () -> Unit = {},
    val onFindFarmer: () -> Unit = {},
    val onPrices: () -> Unit = {},
    val onSync: () -> Unit = {},
    val onOpenDelivery: (String) -> Unit = {},
    val onAllDeliveries: () -> Unit = {},
    val onRejected: () -> Unit = {},
    val onFixFarmer: (String) -> Unit = {},
    val onChoosePoint: () -> Unit = {},
)

@Composable
fun HomeContent(ui: HomeUi, actions: HomeActions, photoUrl: String?) {
    LazyColumn(Modifier.fillMaxSize().background(Palette.Canvas), contentPadding = PaddingValues(bottom = 28.dp)) {
        item { HomeHero(ui, actions, photoUrl) }
        if (ui.needsPoint) {
            item {
                AppCard(Modifier.padding(start = 20.dp, end = 20.dp, top = 16.dp), color = Palette.AmberBg, onClick = actions.onChoosePoint) {
                    Text("Choose your collection point", style = MaterialTheme.typography.titleMedium, color = Palette.Amber)
                    Text("Your business has more than one. Pick the one this phone is at, so new farmers are registered there.",
                        style = MaterialTheme.typography.bodySmall, color = Palette.Ink)
                    Text("Choose now  ›", style = MaterialTheme.typography.labelLarge, color = Palette.Amber,
                        fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 8.dp))
                }
            }
        }
        item { UploadCard(ui, actions) }
        item {
            SectionHeader("Quick actions")
            Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp), horizontalArrangement = Arrangement.SpaceEvenly) {
                QuickAction(Icons.Filled.Add, "Record\ndelivery", actions.onRecord, Modifier.weight(1f))
                QuickAction(Icons.Filled.Person, "Register\nfarmer", actions.onRegister, Modifier.weight(1f))
                QuickAction(Icons.Filled.Search, "Find\nfarmer", actions.onFindFarmer, Modifier.weight(1f))
                QuickAction(Icons.Filled.ShoppingCart, "Today's\nprices", actions.onPrices, Modifier.weight(1f))
            }
        }
        item {
            SectionHeader("Today's prices", if (ui.prices.isNotEmpty()) "See all" else null, actions.onPrices)
            if (ui.prices.isEmpty()) {
                Text("No prices on this phone yet. The owner sets them in the web app, then they download when the phone syncs.",
                    style = MaterialTheme.typography.bodySmall, color = Palette.Muted, modifier = Modifier.padding(horizontal = 20.dp))
            } else {
                LazyRow(contentPadding = PaddingValues(horizontal = 20.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    items(ui.prices.take(10)) { p -> PriceCard(p) }
                }
            }
        }
        item { SectionHeader("Recent deliveries", if (ui.recent.isNotEmpty()) "View all" else null, actions.onAllDeliveries) }
        if (ui.recent.isEmpty()) {
            item {
                EmptyState("🧺", "No deliveries yet", "Weigh the farmer's produce and record it here. It saves on the phone even without signal.",
                    Modifier.padding(horizontal = 20.dp), "Record delivery" to actions.onRecord)
            }
        }
        items(ui.recent.take(5), key = { it.clientUuid }) { d ->
            DeliveryCard(d, { actions.onOpenDelivery(d.clientUuid) }, Modifier.padding(horizontal = 20.dp, vertical = 5.dp))
        }
        if (ui.newFarmers.isNotEmpty()) {
            item { SectionHeader("New farmers on this phone") }
            items(ui.newFarmers, key = { "nf-" + it.clientUuid }) { f ->
                val rejected = f.state == SyncState.ERROR
                FarmerCard(
                    f.fullName, "New · ${phoneLabel(f.phone)}", { if (rejected) actions.onFixFarmer(f.clientUuid) else actions.onRecord() },
                    Modifier.padding(horizontal = 20.dp, vertical = 5.dp),
                    status = if (rejected) "Tap to fix" to Tone.Problem else "Not uploaded" to Tone.Waiting,
                    note = f.error?.takeIf { rejected },
                )
            }
        }
    }
}

@Composable
private fun HomeHero(ui: HomeUi, actions: HomeActions, photoUrl: String?) {
    HeroPhoto(photoUrl, Modifier.fillMaxWidth().height(350.dp), RoundedCornerShape(bottomStart = 28.dp, bottomEnd = 28.dp)) {
        Column(Modifier.fillMaxSize().statusBarsPadding().padding(start = 20.dp, end = 20.dp, top = 12.dp, bottom = 20.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Avatar(ui.name, 44.dp, onPhoto = true)
                Spacer(Modifier.width(10.dp))
                Column(Modifier.weight(1f)) {
                    Text(greeting() + ",", style = MaterialTheme.typography.bodySmall, color = Color.White.copy(alpha = 0.85f))
                    Text(ui.name, style = MaterialTheme.typography.titleMedium, color = Color.White, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                RoundIconButton(Icons.Filled.Refresh, "Sync now", actions.onSync, dot = ui.unsynced > 0, onPhoto = true)
            }
            Spacer(Modifier.weight(1f))
            Text("Today at", style = MaterialTheme.typography.titleMedium, color = Color.White.copy(alpha = 0.85f), fontWeight = FontWeight.Normal)
            Text(ui.point ?: "your buying centre", style = MaterialTheme.typography.headlineLarge, color = Color.White, maxLines = 2,
                overflow = TextOverflow.Ellipsis)
            Spacer(Modifier.height(16.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                GlassTile("Deliveries", "${ui.today.size}", "recorded today", Modifier.weight(1f))
                GlassTile("Net weight", kg(ui.todayKg), "kg today", Modifier.weight(1f))
                GlassTile("To upload", "${ui.unsynced}", if (ui.unsynced == 0) "all sent" else "on this phone", Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun UploadCard(ui: HomeUi, actions: HomeActions) {
    val rejected = ui.rejected
    AppCard(
        Modifier.padding(start = 20.dp, end = 20.dp, top = 16.dp).fillMaxWidth(), color = Palette.Leaf700,
        onClick = if (rejected > 0) actions.onRejected else null, padding = 18.dp,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("Uploads", style = MaterialTheme.typography.labelLarge, color = Color.White.copy(alpha = 0.8f))
                Text(
                    when {
                        rejected > 0 -> "$rejected ${if (rejected == 1) "needs" else "need"} fixing"
                        ui.unsynced > 0 -> "${ui.unsynced} waiting"
                        else -> "All uploaded"
                    },
                    style = MaterialTheme.typography.headlineSmall, color = Color.White,
                )
                Text(
                    when {
                        rejected > 0 -> "The server rejected these. Tap to see why and fix them."
                        ui.unsynced > 0 -> "They upload by themselves when the phone has signal."
                        else -> "Every delivery on this phone has reached the server."
                    },
                    style = MaterialTheme.typography.bodySmall, color = Color.White.copy(alpha = 0.8f),
                )
            }
            Spacer(Modifier.width(12.dp))
            Icon(
                when {
                    rejected > 0 -> Icons.Filled.Warning
                    ui.unsynced > 0 -> Icons.Filled.Refresh
                    else -> Icons.Filled.CheckCircle
                },
                null, tint = Color.White.copy(alpha = 0.9f), modifier = Modifier.size(44.dp),
            )
        }
        HorizontalDivider(Modifier.padding(vertical = 14.dp), color = Color.White.copy(alpha = 0.15f))
        Row(verticalAlignment = Alignment.CenterVertically) {
            MiniStat("${ui.farmersOnPhone}", "farmers on phone")
            Spacer(Modifier.width(20.dp))
            MiniStat("${ui.newFarmers.size}", "new farmers")
            Spacer(Modifier.weight(1f))
            Text("Sync now  ›", color = Color.White, fontWeight = FontWeight.SemiBold,
                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(onClick = actions.onSync).padding(6.dp))
        }
    }
}

@Composable
private fun MiniStat(value: String, caption: String) {
    Column {
        Text(value, style = MaterialTheme.typography.titleMedium, color = Color.White)
        Text(caption, style = MaterialTheme.typography.labelSmall, color = Color.White.copy(alpha = 0.75f))
    }
}

@Composable
private fun PriceCard(p: PriceEntity) {
    AppCard(Modifier.width(150.dp), padding = 14.dp) {
        CropBadge(p.crop, 40.dp)
        Spacer(Modifier.height(8.dp))
        Text(produce(p.crop, p.variety), style = MaterialTheme.typography.titleSmall, color = Palette.Ink, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(label(p.grade), style = MaterialTheme.typography.bodySmall, color = Palette.Muted, maxLines = 1)
        Spacer(Modifier.height(6.dp))
        Text("KES ${pricePerKg(p.pricePerKg)}", style = MaterialTheme.typography.titleMedium, color = Palette.Leaf700)
        Text("per kg", style = MaterialTheme.typography.labelSmall, color = Palette.Muted)
    }
}

// ---------------------------------------------------------------- Deliveries

val DELIVERY_FILTERS = listOf("All", "Waiting", "Uploaded", "Rejected")

@Composable
fun DeliveriesContent(all: List<DeliveryEntity>, today: List<DeliveryEntity>, filter: Int, onFilter: (Int) -> Unit, onOpen: (String) -> Unit, onSync: () -> Unit) {
    val waiting = all.count { it.state == SyncState.PENDING }
    val uploaded = all.count { it.state == SyncState.SYNCED }
    val rejected = all.count { it.state == SyncState.ERROR }
    val shown = when (filter) {
        1 -> all.filter { it.state == SyncState.PENDING }
        2 -> all.filter { it.state == SyncState.SYNCED }
        3 -> all.filter { it.state == SyncState.ERROR }
        else -> all
    }
    val todayKg = today.fold(BigDecimal.ZERO) { acc, d -> acc + d.net() }
    val todayKes = today.mapNotNull { it.value() }.fold(BigDecimal.ZERO, BigDecimal::add)
    LazyColumn(Modifier.fillMaxSize().background(Palette.Canvas).statusBarsPadding(), contentPadding = PaddingValues(bottom = 96.dp)) {
        item {
            ScreenTitle("Recorded on this phone", "Deliveries") {
                RoundIconButton(Icons.Filled.Refresh, "Sync now", onSync, dot = waiting > 0)
            }
        }
        item {
            SummaryStrip(
                listOf("${today.size}" to "deliveries today", kg(todayKg) to "kg today", kes(todayKes).removePrefix("KES ") to "KES today"),
                Modifier.padding(horizontal = 20.dp),
            )
        }
        item {
            PillRow(listOf("All ${all.size}", "Waiting $waiting", "Uploaded $uploaded", "Rejected $rejected"), filter, onFilter,
                Modifier.padding(top = 16.dp, bottom = 6.dp))
        }
        if (shown.isEmpty()) {
            item {
                EmptyState(
                    if (filter == 3) "✅" else "🧺",
                    if (filter == 0) "No deliveries yet" else "Nothing here",
                    when (filter) {
                        1 -> "Every delivery on this phone has uploaded."
                        3 -> "The server has not rejected any delivery."
                        else -> "Deliveries you record appear here, newest first."
                    },
                    Modifier.padding(horizontal = 20.dp, vertical = 10.dp),
                )
            }
        }
        var lastDay: String? = null
        shown.forEach { d ->
            val day = dayLabel(d.createdAtMillis)
            if (day != lastDay) {
                lastDay = day
                item(key = "day-$day") {
                    Text(day, style = MaterialTheme.typography.labelLarge, color = Palette.Muted,
                        modifier = Modifier.padding(start = 20.dp, top = 14.dp, bottom = 4.dp))
                }
            }
            item(key = d.clientUuid) {
                DeliveryCard(d, { onOpen(d.clientUuid) }, Modifier.padding(horizontal = 20.dp, vertical = 5.dp))
            }
        }
    }
}

// ---------------------------------------------------------------- Farmers

val FARMER_FILTERS = listOf("All", "New on this phone", "Needs fixing")

@Composable
fun FarmersContent(
    farmers: List<FarmerEntity>,
    pending: List<PendingFarmerEntity>,
    query: String,
    onQuery: (String) -> Unit,
    filter: Int,
    onFilter: (Int) -> Unit,
    onPick: (FarmerEntity) -> Unit,
    onFix: (String) -> Unit,
) {
    val byUuid = pending.associateBy { it.clientUuid }
    val rejected = pending.count { it.state == SyncState.ERROR }
    val shown = when (filter) {
        1 -> farmers.filter { it.isLocal }
        2 -> farmers.filter { f -> f.clientUuid?.let { byUuid[it]?.state } == SyncState.ERROR }
        else -> farmers
    }
    LazyColumn(Modifier.fillMaxSize().background(Palette.Canvas).statusBarsPadding(), contentPadding = PaddingValues(bottom = 96.dp)) {
        item { ScreenTitle("Tap a farmer to record a delivery", "Farmers") }
        item {
            AppTextField(query, onQuery, "Search by name, code or phone", Modifier.padding(horizontal = 20.dp), leading = Icons.Filled.Search)
        }
        item {
            SummaryStrip(
                listOf("${farmers.count { !it.isLocal }}" to "on this phone", "${pending.size}" to "new, not uploaded", "$rejected" to if (rejected == 1) "needs fixing" else "need fixing"),
                Modifier.padding(start = 20.dp, end = 20.dp, top = 12.dp),
            )
        }
        item { PillRow(FARMER_FILTERS, filter, onFilter, Modifier.padding(top = 16.dp, bottom = 10.dp)) }
        if (shown.isEmpty()) {
            item {
                EmptyState(
                    "🧑‍🌾",
                    if (query.isNotBlank()) "No farmer matches" else "No farmers here",
                    if (query.isNotBlank()) "Check the spelling, or register the farmer if they are new."
                    else "Farmers download when you sign in. New farmers you register appear here at once.",
                    Modifier.padding(horizontal = 20.dp),
                )
            }
        }
        items(shown, key = { it.id }) { f ->
            val rejectedReg = f.clientUuid?.let { byUuid[it] }?.takeIf { it.state == SyncState.ERROR }
            val status = when {
                rejectedReg != null -> "Tap to fix" to Tone.Problem
                f.isLocal -> "Not uploaded" to Tone.Waiting
                else -> null
            }
            FarmerCard(
                f.fullName, "${f.farmerCode.ifEmpty { "New" }} · ${phoneLabel(f.phone)}",
                { if (rejectedReg != null) onFix(rejectedReg.clientUuid) else onPick(f) },
                Modifier.padding(horizontal = 20.dp, vertical = 5.dp), status = status,
                note = rejectedReg?.error,
            )
        }
    }
}

// ---------------------------------------------------------------- Prices

@Composable
fun PricesContent(prices: List<PriceEntity>, onSync: () -> Unit) {
    LazyColumn(Modifier.fillMaxSize().background(Palette.Canvas).statusBarsPadding(), contentPadding = PaddingValues(bottom = 28.dp)) {
        item {
            ScreenTitle("Set by the owner in the web app", "Today's prices") {
                RoundIconButton(Icons.Filled.Refresh, "Download prices", onSync)
            }
        }
        if (prices.isEmpty()) {
            item {
                EmptyState("🏷️", "No prices on this phone yet",
                    "The owner sets prices in the ShambaPay web app. They download when you sign in and each time the phone syncs.",
                    Modifier.padding(horizontal = 20.dp), "Sync now" to onSync)
            }
        }
        items(prices.groupBy { it.crop }.toList(), key = { it.first }) { (crop, list) ->
            AppCard(Modifier.padding(horizontal = 20.dp, vertical = 6.dp).fillMaxWidth()) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    CropBadge(crop, 48.dp)
                    Spacer(Modifier.width(12.dp))
                    Column {
                        Text(label(crop), style = MaterialTheme.typography.titleMedium, color = Palette.Ink)
                        Text("${list.size} ${if (list.size == 1) "price" else "prices"}", style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
                    }
                }
                Spacer(Modifier.height(10.dp))
                list.forEachIndexed { i, p ->
                    if (i > 0) HorizontalDivider(color = Palette.Line)
                    Row(Modifier.fillMaxWidth().padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(label(p.grade), style = MaterialTheme.typography.bodyLarge, color = Palette.Ink)
                            Text(label(p.variety).ifEmpty { "Any variety" }, style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
                        }
                        Text("KES ${pricePerKg(p.pricePerKg)}", style = MaterialTheme.typography.titleMedium, color = Palette.Leaf700)
                        Text(" /kg", style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
                    }
                }
            }
        }
        if (prices.isNotEmpty()) {
            item {
                Text("The server confirms the final price when each delivery uploads.", style = MaterialTheme.typography.bodySmall,
                    color = Palette.Muted, modifier = Modifier.padding(horizontal = 24.dp, vertical = 10.dp))
            }
        }
    }
}

// ---------------------------------------------------------------- Account

data class AccountUi(
    val name: String,
    val role: String?,
    val point: String?,
    val server: String,
    val farmersOnPhone: Int,
    val unsynced: Int,
    val newFarmers: Int,
    val version: String,
)

@Composable
fun AccountContent(
    ui: AccountUi,
    points: List<CollectionPointDto>?,
    onLoadPoints: () -> Unit,
    onChoosePoint: (CollectionPointDto) -> Unit,
    onSync: () -> Unit,
    onSignOut: () -> Unit,
) {
    LazyColumn(
        Modifier.fillMaxSize().background(Palette.Canvas).statusBarsPadding(), contentPadding = PaddingValues(bottom = 28.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item { ScreenTitle("Signed in on this phone", "Account") }
        item {
            AppCard(Modifier.padding(horizontal = 20.dp).fillMaxWidth()) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Avatar(ui.name, 60.dp)
                    Spacer(Modifier.width(14.dp))
                    Column {
                        Text(ui.name, style = MaterialTheme.typography.titleLarge, color = Palette.Ink)
                        Text(
                            when (ui.role) {
                                "owner" -> "Owner"
                                "clerk" -> "Clerk"
                                else -> "Staff"
                            },
                            style = MaterialTheme.typography.bodyMedium, color = Palette.Muted,
                        )
                    }
                }
            }
        }
        item {
            AppCard(Modifier.padding(horizontal = 20.dp).fillMaxWidth()) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(40.dp).clip(CircleShape).background(Palette.Leaf50), contentAlignment = Alignment.Center) {
                        Icon(Icons.Filled.LocationOn, null, tint = Palette.Leaf700)
                    }
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text("Collection point", style = MaterialTheme.typography.labelLarge, color = Palette.Muted)
                        Text(ui.point ?: "Not chosen yet", style = MaterialTheme.typography.titleMedium,
                            color = if (ui.point == null) Palette.Amber else Palette.Ink)
                    }
                }
                if (ui.role == "owner") {
                    Spacer(Modifier.height(10.dp))
                    Text("Owners can record for any collection point. Choose the one this phone is at.",
                        style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
                    Spacer(Modifier.height(10.dp))
                    if (points == null) {
                        SecondaryButton("Change collection point", onLoadPoints)
                    } else {
                        points.forEach { p ->
                            Row(
                                Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable { onChoosePoint(p) }.padding(vertical = 2.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                RadioButton(selected = p.name == ui.point, onClick = { onChoosePoint(p) },
                                    colors = RadioButtonDefaults.colors(selectedColor = Palette.Leaf700))
                                Text(p.name, style = MaterialTheme.typography.bodyLarge, color = Palette.Ink)
                            }
                        }
                    }
                } else {
                    Spacer(Modifier.height(6.dp))
                    Text("Set by the owner on your account.", style = MaterialTheme.typography.bodySmall, color = Palette.Muted)
                }
            }
        }
        item {
            AppCard(Modifier.padding(horizontal = 20.dp).fillMaxWidth()) {
                Text("This phone", style = MaterialTheme.typography.titleMedium, color = Palette.Ink)
                Spacer(Modifier.height(4.dp))
                InfoRow("Farmers on phone", "${ui.farmersOnPhone}")
                InfoRow("Deliveries waiting to upload", "${ui.unsynced}")
                InfoRow("New farmers not uploaded", "${ui.newFarmers}")
                InfoRow("Server", ui.server)
                InfoRow("App version", ui.version)
            }
        }
        item { PrimaryButton("Sync now", onSync, Modifier.padding(horizontal = 20.dp), icon = Icons.Filled.Refresh) }
        item { SecondaryButton("Sign out", onSignOut, Modifier.padding(horizontal = 20.dp), danger = true) }
        item {
            Text("Sign out is blocked while deliveries or new farmers are still on the phone, so nothing is lost.",
                style = MaterialTheme.typography.bodySmall, color = Palette.Muted, modifier = Modifier.padding(horizontal = 24.dp))
        }
    }
}

@Composable
private fun InfoRow(caption: String, value: String) {
    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(caption, style = MaterialTheme.typography.bodyMedium, color = Palette.Muted, modifier = Modifier.weight(1f))
        Text(value, style = MaterialTheme.typography.bodyMedium, color = Palette.Ink, fontWeight = FontWeight.Medium, maxLines = 1,
            overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(start = 12.dp))
    }
}
