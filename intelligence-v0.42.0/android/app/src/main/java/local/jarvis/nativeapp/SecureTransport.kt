package local.jarvis.nativeapp

import okhttp3.*
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okio.BufferedSink
import java.io.IOException
import java.net.Proxy
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

internal fun privateEndpoint(raw: String): HttpUrl {
    val url = raw.toHttpUrl()
    require(url.scheme == "https" && url.host.endsWith(".ts.net") && url.host.length > 7)
    require(url.username.isEmpty() && url.password.isEmpty() && url.query == null && url.fragment == null && url.encodedPath == "/")
    return url
}

/** No repeatable body, redirects, challenge authentication, proxy or disk cache.
 * OS certificate and hostname checks remain enabled. No trust-all escape hatch.
 */
internal class OnceBody(private val bytes: ByteArray) : RequestBody() {
    private val written = AtomicBoolean(false)
    override fun contentType() = "application/json; charset=utf-8".toMediaType()
    override fun contentLength() = bytes.size.toLong()
    override fun isOneShot() = true
    override fun writeTo(sink: BufferedSink) {
        check(written.compareAndSet(false, true)) { "Automatic request replay refused" }
        sink.write(bytes)
    }
}
internal fun secureHttpClient() = OkHttpClient.Builder()
    .retryOnConnectionFailure(false).followRedirects(false).followSslRedirects(false)
    .authenticator(Authenticator.NONE).proxyAuthenticator(Authenticator.NONE)
    .proxy(Proxy.NO_PROXY).cookieJar(CookieJar.NO_COOKIES).cache(null)
    .connectTimeout(10, TimeUnit.SECONDS).readTimeout(15, TimeUnit.SECONDS)
    .writeTimeout(10, TimeUnit.SECONDS).callTimeout(20, TimeUnit.SECONDS).build()

class SecureTransport : NativeTransport {
    private val http = secureHttpClient()
    @Volatile private var endpoint: HttpUrl? = null
    @Volatile private var token: String? = null
    @Volatile private var generation = 0L
    override val available get() = endpoint != null && token != null
    fun authenticate(base: String, path: String, body: ByteArray, done: (Result<ByteArray>) -> Unit) {
        require(path in listOf("v1/pair", "v1/session"))
        close(); val url = privateEndpoint(base); val issued = generation
        post(url.resolve(path)!!, body, null) { result ->
            if (issued == generation) done(result)
        }
    }
    fun admit(base: String, bearer: String) {
        require(bearer.matches(Regex("[A-Za-z0-9_-]{43}")))
        endpoint = privateEndpoint(base); token = bearer
    }
    override fun submit(command: ByteArray, completion: (Result<ByteArray>) -> Unit) {
        val base = endpoint; val bearer = token; val issued = generation
        if (base == null || bearer == null) { completion(Result.failure(IOException("Connection held"))); return }
        post(base.resolve("v1/commands")!!, command, bearer) { result ->
            if (issued == generation) completion(result)
        }
    }
    private fun post(url: HttpUrl, bytes: ByteArray, bearer: String?, done: (Result<ByteArray>) -> Unit) {
        require(bytes.size <= 32768)
        val request = Request.Builder().url(url).header("Accept", "application/json")
            .header("Accept-Encoding", "identity").post(OnceBody(bytes)).apply {
                if (bearer != null) header("Authorization", "Bearer $bearer")
            }.build()
        http.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) { done(Result.failure(IOException("Delivery unconfirmed; inspect outcome"))) }
            override fun onResponse(call: Call, response: Response) {
                val result = runCatching { response.use {
                    require(it.code == 200 && it.header("Content-Type")?.startsWith("application/json") == true)
                    val source = it.body.source(); val output = okio.Buffer()
                    while (true) {
                        val count = source.read(output, 8192)
                        if (count == -1L) break
                        require(output.size <= 131072) { "Response bound" }
                    }
                    output.readByteArray()
                } }
                done(result)
            }
        })
    }
    override fun close() { generation++; token = null; endpoint = null; http.dispatcher.cancelAll(); http.connectionPool.evictAll() }
}
