package local.jarvis.nativeapp

import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester

/** Ordinary keyboard focus only. TalkBack restoration still needs physical qualification. */
@Composable internal fun workReturnFocus(owner:JarvisViewModel,control:String):Modifier {
    val requester=remember { FocusRequester() }
    val anchor=owner.workbenchFocus
    LaunchedEffect(anchor,control) {
        if(anchor?.control==control && anchor.keyboard && owner.workbenchPanel==anchor.panel &&
            owner.visibleWorkbench()?.let { anchor.valid(it,owner.document.request) }==true) {
            withFrameNanos { } // Button is attached and measured before requesting focus.
            if(owner.workbenchFocus==anchor && requester.requestFocus()) owner.workbenchFocus=null
        }
    }
    return Modifier.focusRequester(requester)
}
