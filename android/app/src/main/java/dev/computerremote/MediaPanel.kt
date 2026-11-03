package dev.computerremote

import android.view.Gravity
import android.view.View
import android.widget.*

/** Focused player controls; presentation and power belong in Tools. */
class MediaPanel(
    private val ui: Ui, private val profile: String,
    private val onProfile: (String) -> Unit,
    private val action: (String) -> Unit,
    private val back: () -> Unit
) {
    fun create(): LinearLayout {
        val body=ui.column()
        ui.add(body,ui.label("Now playing",24f))
        ui.add(body,ui.label("Focus the video or player on your computer.",14f,ui.muted))
        val profiles=listOf("auto","youtube","netflix","vlc","generic")
        val names=listOf("Auto detect player","YouTube","Netflix","VLC","Other player · generic")
        val hint=ui.label("",12f,ui.muted)
        var backward:Button?=null;var forward:Button?=null
        fun explain(value:String) {
            val generic=value=="generic"
            backward?.text=if(generic)"↶\nSeek" else "↶\n10s"
            forward?.text=if(generic)"↷\nSeek" else "↷\n10s"
            backward?.contentDescription=if(generic)"Seek backward" else "Rewind 10 seconds"
            forward?.contentDescription=if(generic)"Seek forward" else "Forward 10 seconds"
            hint.text=when(value){
            "auto" -> "Recognized players use their own shortcuts. Choose a player if detection fails."
            "generic" -> "Seek duration depends on the player. Exact 10-second seeking is not available everywhere."
            else -> "10-second seek uses $value shortcuts. Custom player hotkeys may differ."
        } }
        ui.add(body,ui.spinner(names,profiles.indexOf(profile).coerceAtLeast(0)){index->onProfile(profiles[index]);explain(profiles[index])},48)
        explain(profile);ui.add(body,hint)
        val transport=ui.row().apply{gravity=Gravity.CENTER;setPadding(0,ui.dp(18),0,ui.dp(18))}
        fun round(title:String,description:String,value:String,primary:Boolean=false,size:Int=80):Button{
            val button=ui.button(title,primary){action(value)}.apply{
                contentDescription=description;textSize=if(primary)26f else 18f
                background=ui.touchShape(if(primary)ui.accent else ui.panel,size/2)
            }
            transport.addView(button,LinearLayout.LayoutParams(if(primary)ui.dp(size) else 0,ui.dp(size),if(primary)0f else 1f).apply{setMargins(ui.dp(5),0,ui.dp(5),0)})
            return button
        }
        backward=round("↶\n10s","Rewind 10 seconds","seek_backward")
        round("▶ Ⅱ","Play / pause","play_pause",true,104)
        forward=round("↷\n10s","Forward 10 seconds","seek_forward")
        explain(profile)
        ui.add(body,transport)
        ui.buttons(body,"Previous track" to {action("previous")},"Next track" to {action("next")})
        ui.add(body,ui.label("Volume",16f))
        ui.buttons(body,"Volume −" to {action("volume_down")},"Mute" to {action("mute")},"Volume +" to {action("volume_up")})
        ui.add(body,ui.label("Navigation",16f))
        val row=ui.row()
        row.addView(ui.button("‹  Back"){back()}.apply{contentDescription="Computer Back"},LinearLayout.LayoutParams(0,ui.dp(48),1f).apply{marginEnd=ui.dp(8)})
        row.addView(ui.button("Fullscreen"){action("fullscreen")},LinearLayout.LayoutParams(0,ui.dp(48),1f))
        ui.add(body,row)
        ui.add(body,ui.label("Your phone’s volume buttons also control the computer volume.",12f,ui.muted))
        return body
    }
}
