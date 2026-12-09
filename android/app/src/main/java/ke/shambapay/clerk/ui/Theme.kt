package ke.shambapay.clerk.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight

/** The same greens as the web app (web/src/app/globals.css), plus status colours. */
object Palette {
    val Leaf900 = Color(0xFF0D3320)
    val Leaf700 = Color(0xFF185A36)
    val Leaf600 = Color(0xFF1F6F43)
    val Leaf500 = Color(0xFF2F8A57)
    val Leaf200 = Color(0xFFB9DFC6)
    val Leaf100 = Color(0xFFDCEFE2)
    val Leaf50 = Color(0xFFF1F8F3)
    val Canvas = Color(0xFFF4F6F1)
    val Ink = Color(0xFF14231A)
    val Muted = Color(0xFF5B6B60)
    val Line = Color(0xFFE3E8E1)
    val Amber = Color(0xFF9A5B00)
    val AmberBg = Color(0xFFFFF1D6)
    val Red = Color(0xFFC62828)
    val RedBg = Color(0xFFFDECEC)
}

/** Fields photo shown behind the home and sign-in headers. Loaded once, then cached on the phone. */
const val FIELDS_PHOTO = "https://images.unsplash.com/photo-1560603248-7a0649f99bed?auto=format&fit=crop&w=1080&q=60"

private val Base = Typography()

private val AppTypography = Base.copy(
    headlineLarge = Base.headlineLarge.copy(fontWeight = FontWeight.SemiBold),
    headlineMedium = Base.headlineMedium.copy(fontWeight = FontWeight.SemiBold),
    headlineSmall = Base.headlineSmall.copy(fontWeight = FontWeight.SemiBold),
    titleLarge = Base.titleLarge.copy(fontWeight = FontWeight.SemiBold),
    titleMedium = Base.titleMedium.copy(fontWeight = FontWeight.SemiBold),
    titleSmall = Base.titleSmall.copy(fontWeight = FontWeight.SemiBold),
)

@Composable
fun ShambaPayTheme(content: @Composable () -> Unit) {
    val scheme = lightColorScheme(
        primary = Palette.Leaf700,
        onPrimary = Color.White,
        primaryContainer = Palette.Leaf100,
        onPrimaryContainer = Palette.Leaf900,
        secondary = Palette.Leaf500,
        background = Palette.Canvas,
        onBackground = Palette.Ink,
        surface = Color.White,
        onSurface = Palette.Ink,
        surfaceVariant = Palette.Leaf50,
        onSurfaceVariant = Palette.Muted,
        outline = Palette.Line,
        outlineVariant = Palette.Line,
        error = Palette.Red,
    )
    MaterialTheme(colorScheme = scheme, typography = AppTypography, content = content)
}
