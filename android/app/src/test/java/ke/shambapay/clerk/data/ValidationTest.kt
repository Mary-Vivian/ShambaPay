package ke.shambapay.clerk.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ValidationTest {
    @Test
    fun normalizesKenyanPhonesLikeTheApi() {
        assertEquals("254712345678", Validation.normalizePhone("0712 345 678"))
        assertEquals("254112345678", Validation.normalizePhone("+254-112-345-678"))
        assertEquals("254712345678", Validation.normalizePhone("712345678"))
        assertNull(Validation.normalizePhone("0612345678"))
        assertNull(Validation.normalizePhone("07123"))
    }

    @Test
    fun formNeedsNameIdPhoneCountyAndConsent() {
        val empty = FarmerForm().errors()
        assertTrue(empty.keys.containsAll(listOf("fullName", "nationalId", "phone", "county", "consentData")))
        val ok = FarmerForm(fullName = "Njeri", nationalId = "3123 4567", phone = "0722555111", county = "Murang'a", consentData = true)
        assertEquals(emptyMap<String, String>(), ok.errors())
        assertTrue("farmSizeAcres" in ok.copy(farmSizeAcres = "big").errors())
    }
}
