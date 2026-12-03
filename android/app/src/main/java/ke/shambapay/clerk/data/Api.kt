package ke.shambapay.clerk.data

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import okhttp3.Authenticator
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Query
import java.util.concurrent.TimeUnit

@Serializable
data class LoginRequest(val email: String, val password: String)

@Serializable
data class CollectionPointDto(val id: Long, val name: String)

@Serializable
data class UserDto(val name: String, val role: String, @SerialName("collection_point") val collectionPoint: CollectionPointDto? = null)

@Serializable
data class LoginResponse(val access: String, val refresh: String, val user: UserDto)

@Serializable
data class RefreshRequest(val refresh: String)

@Serializable
data class RefreshResponse(val access: String, val refresh: String? = null)

@Serializable
data class FarmerDto(
    val id: Long,
    @SerialName("farmer_code") val farmerCode: String,
    @SerialName("full_name") val fullName: String,
    @SerialName("mpesa_phone") val phone: String,
    @SerialName("collection_point") val collectionPoint: Long,
    @SerialName("updated_at") val updatedAt: String,
)

@Serializable
data class FarmerLookupResponse(@SerialName("server_time") val serverTime: String, val results: List<FarmerDto>)

@Serializable
data class PriceDto(val crop: String, val variety: String, val grade: String, @SerialName("price_per_kg") val pricePerKg: String)

@Serializable
data class PricesResponse(val results: List<PriceDto>)

@Serializable
data class DeliveryUpload(
    @SerialName("client_uuid") val clientUuid: String,
    val farmer: String,
    val crop: String,
    val variety: String,
    val grade: String,
    @SerialName("crate_count") val crateCount: Int,
    @SerialName("gross_kg") val grossKg: String,
    @SerialName("tare_kg") val tareKg: String,
    @SerialName("dry_matter_pct") val dryMatterPct: String? = null,
    @SerialName("maturity_pass") val maturityPass: Boolean? = null,
    @SerialName("delivered_at") val deliveredAt: String,
)

@Serializable
data class SyncRequest(val deliveries: List<DeliveryUpload>)

@Serializable
data class ServerDelivery(
    @SerialName("receipt_no") val receiptNo: String,
    @SerialName("net_kg") val netKg: String,
    val amount: String,
)

@Serializable
data class SyncResult(
    @SerialName("client_uuid") val clientUuid: String,
    val result: String,
    val delivery: ServerDelivery? = null,
    val errors: JsonElement? = null,
)

@Serializable
data class SyncResponse(val results: List<SyncResult>)

interface ShambaApi {
    @POST("auth/login/")
    suspend fun login(@Body body: LoginRequest): LoginResponse

    @GET("farmers/lookup/")
    suspend fun farmers(@Query("updated_since") updatedSince: String?): FarmerLookupResponse

    @GET("prices/current/")
    suspend fun prices(): PricesResponse

    @POST("deliveries/sync/")
    suspend fun sync(@Body body: SyncRequest): SyncResponse
}

private interface RefreshApi {
    @POST("auth/refresh/")
    suspend fun refresh(@Body body: RefreshRequest): RefreshResponse
}

val json = Json { ignoreUnknownKeys = true; explicitNulls = false }

object ApiFactory {
    fun create(baseUrl: String, session: Session): ShambaApi {
        val url = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
        val converter = json.asConverterFactory("application/json".toMediaType())
        val plain = OkHttpClient.Builder().connectTimeout(20, TimeUnit.SECONDS).readTimeout(60, TimeUnit.SECONDS).build()
        val refreshApi = Retrofit.Builder().baseUrl(url).client(plain).addConverterFactory(converter).build().create(RefreshApi::class.java)

        val client = plain.newBuilder()
            .addInterceptor { chain ->
                val token = runBlocking { session.current().access }
                val req = if (token != null) chain.request().newBuilder().header("Authorization", "Bearer $token").build() else chain.request()
                chain.proceed(req)
            }
            .authenticator(TokenAuthenticator(session, refreshApi))
            .build()
        return Retrofit.Builder().baseUrl(url).client(client).addConverterFactory(converter).build().create(ShambaApi::class.java)
    }
}

/** On a 401, swap the refresh token for a new access token once, then retry. */
private class TokenAuthenticator(private val session: Session, private val api: RefreshApi) : Authenticator {
    override fun authenticate(route: Route?, response: Response): Request? {
        if (response.priorResponse != null) return null
        return runBlocking {
            val refresh = session.current().refresh ?: return@runBlocking null
            try {
                val r = api.refresh(RefreshRequest(refresh))
                session.updateTokens(r.access, r.refresh)
                response.request.newBuilder().header("Authorization", "Bearer ${r.access}").build()
            } catch (e: Exception) {
                null
            }
        }
    }
}
