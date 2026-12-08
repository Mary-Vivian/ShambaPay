package ke.shambapay.clerk.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.AsyncImage
import ke.shambapay.clerk.data.DeliveryEntity
import ke.shambapay.clerk.data.SyncState
import java.math.BigDecimal
import java.math.RoundingMode
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

// ---------- Formatting ----------

fun label(slug: String) = slug.split('_').joinToString(" ") { w -> w.replaceFirstChar { it.uppercase() } }

/** "Hass Avocado", or just "Avocado" when there is no variety. */
fun produce(crop: String, variety: String) = "${label(variety)} ${label(crop)}".trim()

fun kes(value: BigDecimal) = "KES " + String.format(Locale.US, "%,.0f", value)

fun kg(value: BigDecimal) = value.setScale(1, RoundingMode.HALF_UP).stripTrailingZeros().toPlainString()

fun pricePerKg(raw: String) = runCatching { BigDecimal(raw).stripTrailingZeros().toPlainString() }.getOrDefault(raw)

fun phoneLabel(phone: String) =
    if (phone.length == 12 && phone.startsWith("254")) "+254 ${phone.substring(3, 6)} ${phone.substring(6, 9)} ${phone.substring(9)}" else phone

fun initials(name: String) = name.split(' ').filter { it.isNotBlank() }.take(2).joinToString("") { it.first().uppercase() }.ifEmpty { "?" }

fun greeting(now: LocalTime = LocalTime.now()) = when {
    now.hour < 12 -> "Good morning"
    now.hour < 17 -> "Good afternoon"
    else -> "Good evening"
}

fun startOfToday(): Long = LocalDate.now().atStartOfDay(ZoneId.systemDefault()).toInstant().toEpochMilli()

fun dayLabel(millis: Long): String {
    val day = Instant.ofEpochMilli(millis).atZone(ZoneId.systemDefault()).toLocalDate()
    val today = LocalDate.now()
    return when (day) {
        today -> "Today"
        today.minusDays(1) -> "Yesterday"
        else -> day.format(DateTimeFormatter.ofPattern("EEE d MMM", Locale.UK))
    }
}

fun timeLabel(millis: Long): String =
    Instant.ofEpochMilli(millis).atZone(ZoneId.systemDefault()).toLocalTime().format(DateTimeFormatter.ofPattern("HH:mm"))

fun DeliveryEntity.net(): BigDecimal =
    netKg?.let(::BigDecimal) ?: BigDecimal(grossKg).subtract(BigDecimal(tareKg)).setScale(2, RoundingMode.HALF_UP)

/** The server's amount once uploaded, otherwise the phone's estimate; null when no price was known. */
fun DeliveryEntity.value(): BigDecimal? = amount?.let(::BigDecimal) ?: estimatedPricePerKg?.let { net().multiply(BigDecimal(it)) }

// ---------- Crops ----------

fun cropEmoji(crop: String): String {
    val c = crop.lowercase()
    return when {
        "avocado" in c -> "🥑"
        "mango" in c -> "🥭"
        "banana" in c -> "🍌"
        "tomato" in c -> "🍅"
        "potato" in c -> "🥔"
        "maize" in c || "corn" in c -> "🌽"
        "coffee" in c -> "☕"
        c.startsWith("tea") -> "🍃"
        "macadamia" in c || "nut" in c -> "🌰"
        "pineapple" in c -> "🍍"
        "cabbage" in c || "kale" in c || "sukuma" in c -> "🥬"
        "carrot" in c -> "🥕"
        "onion" in c -> "🧅"
        "orange" in c -> "🍊"
        "lemon" in c || "lime" in c -> "🍋"
        "watermelon" in c -> "🍉"
        "apple" in c -> "🍎"
        "pepper" in c || "chili" in c -> "🌶️"
        "milk" in c -> "🥛"
        else -> "🌱"
    }
}

private val tints = listOf(Color(0xFFDCEFE2), Color(0xFFFFF1D6), Color(0xFFFDE4DC), Color(0xFFE4ECFB), Color(0xFFF1E6F8))

fun cropTint(crop: String): Color = when {
    "avocado" in crop -> tints[0]
    "mango" in crop || "banana" in crop -> tints[1]
    "tomato" in crop -> tints[2]
    else -> tints[Math.floorMod(crop.hashCode(), tints.size)]
}

@Composable
fun CropBadge(crop: String, size: Dp = 52.dp) {
    Box(Modifier.size(size).clip(RoundedCornerShape(size / 3.5f)).background(cropTint(crop)), contentAlignment = Alignment.Center) {
        Text(cropEmoji(crop), fontSize = (size.value * 0.48f).sp)
    }
}

// ---------- Surfaces ----------

@Composable
fun AppCard(
    modifier: Modifier = Modifier,
    color: Color = Color.White,
    onClick: (() -> Unit)? = null,
    padding: Dp = 16.dp,
    content: @Composable ColumnScope.() -> Unit,
) {
    val shape = RoundedCornerShape(20.dp)
    var m = modifier.clip(shape).background(color)
    if (color == Color.White) m = m.border(1.dp, Palette.Line, shape)
    if (onClick != null) m = m.clickable(onClick = onClick)
    Column(m.padding(padding), content = content)
}

/** Photo with a dark wash so white text stays readable. Falls back to a green gradient offline. */
@Composable
fun HeroPhoto(photoUrl: String?, modifier: Modifier, shape: Shape, content: @Composable BoxScope.() -> Unit) {
    Box(modifier.clip(shape).background(Brush.linearGradient(listOf(Palette.Leaf500, Palette.Leaf900)))) {
        if (photoUrl != null) {
            AsyncImage(model = photoUrl, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.matchParentSize())
        }
        Box(
            Modifier.matchParentSize().background(
                Brush.verticalGradient(0f to Color.Black.copy(alpha = 0.45f), 0.45f to Color.Black.copy(alpha = 0.15f), 1f to Color.Black.copy(alpha = 0.7f)),
            ),
        )
        content()
    }
}

@Composable
fun GlassTile(label: String, value: String, unit: String, modifier: Modifier = Modifier) {
    val shape = RoundedCornerShape(16.dp)
    Column(
        modifier.clip(shape).background(Color.White.copy(alpha = 0.16f)).border(1.dp, Color.White.copy(alpha = 0.3f), shape)
            .padding(horizontal = 12.dp, vertical = 10.dp),
    ) {
        Text(label, style = MaterialTheme.typography.labelMedium, color = Color.White.copy(alpha = 0.85f))
        Text(value, style = MaterialTheme.typography.titleLarge, color = Color.White, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(unit, style = MaterialTheme.typography.labelSmall, color = Color.White.copy(alpha = 0.75f), maxLines = 1)
    }
}

@Composable
fun ScreenTitle(kicker: String, title: String, modifier: Modifier = Modifier, actions: @Composable RowScope.() -> Unit = {}) {
    Row(modifier.fillMaxWidth().padding(start = 20.dp, end = 20.dp, top = 12.dp, bottom = 14.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(kicker, style = MaterialTheme.typography.bodyMedium, color = Palette.Muted)
            Text(title, style = MaterialTheme.typography.headlineMedium, color = Palette.Ink)
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), content = actions)
    }
}

@Composable
fun RoundIconButton(icon: ImageVector, description: String, onClick: () -> Unit, dot: Boolean = false, onPhoto: Boolean = false) {
    Box {
        Box(
            Modifier.size(44.dp).clip(CircleShape)
                .background(if (onPhoto) Color.White.copy(alpha = 0.18f) else Color.White)
                .border(1.dp, if (onPhoto) Color.White.copy(alpha = 0.35f) else Palette.Line, CircleShape)
                .clickable(onClick = onClick),
            contentAlignment = Alignment.Center,
        ) {
            Icon(icon, description, tint = if (onPhoto) Color.White else Palette.Ink, modifier = Modifier.size(22.dp))
        }
        if (dot) {
            Box(
                Modifier.align(Alignment.TopEnd).padding(top = 6.dp, end = 6.dp).size(11.dp).clip(CircleShape)
                    .background(Color(0xFFF2A93B)).border(2.dp, Color.White, CircleShape),
            )
        }
    }
}

@Composable
fun SummaryStrip(items: List<Pair<String, String>>, modifier: Modifier = Modifier) {
    AppCard(modifier.fillMaxWidth(), padding = 14.dp) {
        Row(Modifier.height(IntrinsicSize.Min)) {
            items.forEachIndexed { i, (value, caption) ->
                if (i > 0) VerticalDivider(Modifier.fillMaxHeight().padding(horizontal = 12.dp), color = Palette.Line)
                Column(Modifier.weight(1f)) {
                    Text(value, style = MaterialTheme.typography.titleLarge, color = Palette.Ink, maxLines = 1)
                    Text(caption, style = MaterialTheme.typography.bodySmall, color = Palette.Muted, maxLines = 2)
                }
            }
        }
    }
}

@Composable
fun Pill(text: String, selected: Boolean, onClick: () -> Unit) {
    val shape = RoundedCornerShape(50)
    Box(
        Modifier.clip(shape).background(if (selected) Palette.Leaf700 else Color.White)
            .border(1.dp, if (selected) Palette.Leaf700 else Palette.Line, shape)
            .clickable(onClick = onClick).padding(horizontal = 16.dp, vertical = 9.dp),
    ) {
        Text(text, color = if (selected) Color.White else Palette.Ink, style = MaterialTheme.typography.labelLarge)
    }
}

@Composable
fun PillRow(options: List<String>, selected: Int, onSelect: (Int) -> Unit, modifier: Modifier = Modifier) {
    LazyRow(modifier, contentPadding = PaddingValues(horizontal = 20.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        itemsIndexed(options) { i, text -> Pill(text, i == selected) { onSelect(i) } }
    }
}

enum class Tone { Good, Waiting, Problem, Neutral }

@Composable
fun StatusPill(text: String, tone: Tone) {
    val (fg, bg) = when (tone) {
        Tone.Good -> Palette.Leaf700 to Palette.Leaf100
        Tone.Waiting -> Palette.Amber to Palette.AmberBg
        Tone.Problem -> Palette.Red to Palette.RedBg
        Tone.Neutral -> Palette.Muted to Palette.Line
    }
    Text(
        text, color = fg, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.Medium, maxLines = 1,
        modifier = Modifier.clip(RoundedCornerShape(50)).background(bg).padding(horizontal = 10.dp, vertical = 4.dp),
    )
}

@Composable
fun Avatar(name: String, size: Dp = 48.dp, onPhoto: Boolean = false) {
    Box(
        Modifier.size(size).clip(CircleShape).background(if (onPhoto) Color.White else Palette.Leaf100),
        contentAlignment = Alignment.Center,
    ) {
        Text(initials(name), color = Palette.Leaf700, fontWeight = FontWeight.SemiBold, fontSize = (size.value * 0.36f).sp)
    }
}

@Composable
fun SectionHeader(title: String, action: String? = null, onAction: () -> Unit = {}) {
    Row(Modifier.fillMaxWidth().padding(start = 20.dp, end = 20.dp, top = 22.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(title, style = MaterialTheme.typography.titleMedium, color = Palette.Ink, modifier = Modifier.weight(1f))
        if (action != null) {
            Text(action, style = MaterialTheme.typography.labelLarge, color = Palette.Leaf600, fontWeight = FontWeight.SemiBold,
                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(onClick = onAction).padding(4.dp))
        }
    }
}

@Composable
fun QuickAction(icon: ImageVector, text: String, onClick: () -> Unit, modifier: Modifier = Modifier) {
    Column(
        modifier.clip(RoundedCornerShape(16.dp)).clickable(onClick = onClick).padding(vertical = 4.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        val shape = RoundedCornerShape(18.dp)
        Box(Modifier.size(60.dp).clip(shape).background(Palette.Leaf50).border(1.dp, Palette.Leaf100, shape), contentAlignment = Alignment.Center) {
            Icon(icon, null, tint = Palette.Leaf700, modifier = Modifier.size(26.dp))
        }
        Spacer(Modifier.height(6.dp))
        Text(text, style = MaterialTheme.typography.labelMedium, color = Palette.Ink, textAlign = TextAlign.Center, maxLines = 2)
    }
}

@Composable
fun PrimaryButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, icon: ImageVector? = null) {
    Button(
        onClick = onClick, enabled = enabled, modifier = modifier.fillMaxWidth().height(54.dp), shape = RoundedCornerShape(16.dp),
        colors = ButtonDefaults.buttonColors(containerColor = Palette.Leaf700, disabledContainerColor = Palette.Line, disabledContentColor = Palette.Muted),
    ) {
        if (icon != null) {
            Icon(icon, null, modifier = Modifier.size(20.dp))
            Spacer(Modifier.width(8.dp))
        }
        Text(text, style = MaterialTheme.typography.titleSmall)
    }
}

@Composable
fun SecondaryButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, icon: ImageVector? = null, danger: Boolean = false) {
    val color = if (danger) Palette.Red else Palette.Leaf700
    OutlinedButton(
        onClick = onClick, modifier = modifier.fillMaxWidth().height(54.dp), shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, if (danger) Palette.RedBg else Palette.Line),
        colors = ButtonDefaults.outlinedButtonColors(containerColor = Color.White, contentColor = color),
    ) {
        if (icon != null) {
            Icon(icon, null, modifier = Modifier.size(20.dp))
            Spacer(Modifier.width(8.dp))
        }
        Text(text, style = MaterialTheme.typography.titleSmall)
    }
}

@Composable
fun AppTextField(
    value: String,
    onChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    keyboard: KeyboardType = KeyboardType.Text,
    error: String? = null,
    placeholder: String? = null,
    supporting: String? = null,
    visual: VisualTransformation = VisualTransformation.None,
    leading: ImageVector? = null,
) {
    OutlinedTextField(
        value, onChange, label = { Text(label) }, singleLine = true, modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(14.dp), isError = error != null, visualTransformation = visual,
        placeholder = placeholder?.let { { Text(it) } },
        leadingIcon = leading?.let { { Icon(it, null, tint = Palette.Muted) } },
        supportingText = (error ?: supporting)?.let { { Text(it) } },
        keyboardOptions = KeyboardOptions(keyboardType = keyboard),
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = Color.White, unfocusedContainerColor = Color.White, errorContainerColor = Color.White,
            focusedBorderColor = Palette.Leaf600, unfocusedBorderColor = Palette.Line,
        ),
    )
}

@Composable
fun EmptyState(emoji: String, title: String, body: String, modifier: Modifier = Modifier, action: Pair<String, () -> Unit>? = null) {
    AppCard(modifier.fillMaxWidth(), padding = 24.dp) {
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(emoji, fontSize = 40.sp)
            Spacer(Modifier.height(8.dp))
            Text(title, style = MaterialTheme.typography.titleMedium, color = Palette.Ink, textAlign = TextAlign.Center)
            Spacer(Modifier.height(4.dp))
            Text(body, style = MaterialTheme.typography.bodyMedium, color = Palette.Muted, textAlign = TextAlign.Center)
            if (action != null) {
                Spacer(Modifier.height(16.dp))
                PrimaryButton(action.first, action.second)
            }
        }
    }
}

// ---------- Rows ----------

fun DeliveryEntity.status(): Pair<String, Tone> = when (state) {
    SyncState.SYNCED -> (receiptNo ?: "Uploaded") to Tone.Good
    SyncState.PENDING -> (if (farmerCode.isEmpty()) "Waits for farmer" else "Waiting") to Tone.Waiting
    SyncState.ERROR -> "Rejected" to Tone.Problem
}

@Composable
fun DeliveryCard(d: DeliveryEntity, onClick: () -> Unit, modifier: Modifier = Modifier) {
    AppCard(modifier.fillMaxWidth(), onClick = onClick, padding = 14.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            CropBadge(d.crop, 56.dp)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                // The status pill shares the top line with the code and time, so the name and
                // amount below get the full width and never wrap mid-figure.
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("${d.farmerCode.ifEmpty { "New farmer" }} · ${timeLabel(d.createdAtMillis)}",
                        style = MaterialTheme.typography.labelSmall, color = Palette.Muted, maxLines = 1,
                        overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                    val (text, tone) = d.status()
                    StatusPill(text, tone)
                }
                Text(d.farmerName, style = MaterialTheme.typography.titleMedium, color = Palette.Ink, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text("${produce(d.crop, d.variety)} · ${label(d.grade)}", style = MaterialTheme.typography.bodySmall, color = Palette.Muted,
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                Spacer(Modifier.height(4.dp))
                val amount = d.value()?.let { "  ·  ${if (d.amount == null) "≈ " else ""}${kes(it)}" }.orEmpty()
                Text(
                    buildAnnotatedString {
                        withStyle(SpanStyle(color = Palette.Ink, fontWeight = FontWeight.SemiBold)) { append("${kg(d.net())} kg") }
                        withStyle(SpanStyle(color = Palette.Muted)) { append(amount) }
                    },
                    style = MaterialTheme.typography.labelLarge, maxLines = 1, overflow = TextOverflow.Ellipsis,
                )
            }
            Spacer(Modifier.width(4.dp))
            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = Palette.Muted)
        }
        if (d.state == SyncState.ERROR && d.error != null) {
            Text(d.error, style = MaterialTheme.typography.bodySmall, color = Palette.Red, modifier = Modifier.padding(top = 8.dp))
        }
    }
}

@Composable
fun FarmerCard(name: String, subtitle: String, onClick: () -> Unit, modifier: Modifier = Modifier, status: Pair<String, Tone>? = null, note: String? = null) {
    AppCard(modifier.fillMaxWidth(), onClick = onClick, padding = 14.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Avatar(name, 48.dp)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(name, style = MaterialTheme.typography.titleMedium, color = Palette.Ink, maxLines = 1,
                        overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false))
                    if (status != null) {
                        Spacer(Modifier.width(8.dp))
                        StatusPill(status.first, status.second)
                    }
                }
                Text(subtitle, style = MaterialTheme.typography.bodySmall, color = Palette.Muted, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            Spacer(Modifier.width(4.dp))
            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = Palette.Muted)
        }
        if (note != null) Text(note, style = MaterialTheme.typography.bodySmall, color = Palette.Red, modifier = Modifier.padding(top = 8.dp))
    }
}
