package local.jarvis.nativeapp

/** Presentation budget only; never selects a project, provider or authority. */
internal object WorkspaceLayout {
    fun compactChrome(heightDp: Float, fontScale: Float): Boolean = heightDp < 480f || fontScale > 1.3f

    fun supportingWidth(widthDp: Float, heightDp: Float, fontScale: Float, requested: Boolean): Float? {
        if (!requested || !widthDp.isFinite() || !heightDp.isFinite() || !fontScale.isFinite()) return null
        val scale = fontScale.coerceAtLeast(1f)
        val support = 280f * scale
        val minimum = maxOf(840f, 480f * scale + support + 16f)
        return if (widthDp >= minimum && heightDp >= 480f) support else null
    }
}
