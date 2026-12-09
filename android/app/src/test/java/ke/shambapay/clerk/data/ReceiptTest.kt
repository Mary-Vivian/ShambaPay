package ke.shambapay.clerk.data

import org.junit.Assert.assertTrue
import org.junit.Test

class ReceiptTest {
    private val d = DeliveryEntity(
        clientUuid = "6f1d2c1e-8a0b-4c52-9a31-1c7a9e3b2f10", farmerCode = "FM-000123", farmerName = "Wanjiru Kimani",
        crop = "avocado", variety = "hass", grade = "grade_1_export", crateCount = 2, grossKg = "120.50", tareKg = "2.50",
        dryMatterPct = "24.50", maturityPass = true, deliveredAt = "2026-12-03T09:15:00+03:00", createdAtMillis = 0,
        estimatedPricePerKg = "70.00",
    )

    @Test
    fun provisionalReceiptUsesThePhonesPrice() {
        val t = Receipt.text(d, "Jane Clerk", "Kangema")
        assertTrue(t, t.startsWith("ShambaPay receipt provisional 6F1D2C1E"))
        assertTrue(t, "net 118.00 kg" in t)
        assertTrue(t, "Estimated KES 8,260.00 at 70.00/kg" in t)
        assertTrue(t, "03/12/2026 09:15, Kangema" in t)
    }

    @Test
    fun uploadedReceiptUsesTheServersFigures() {
        val t = Receipt.text(d.copy(receiptNo = "D-20261203-0042", netKg = "118.00", amount = "8260.00", state = SyncState.SYNCED), null, null)
        assertTrue(t, t.startsWith("ShambaPay receipt D-20261203-0042"))
        assertTrue(t, "Amount KES 8,260.00" in t && "Estimated" !in t)
    }
}
