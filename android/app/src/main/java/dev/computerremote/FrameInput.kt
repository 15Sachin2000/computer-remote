package dev.computerremote

import android.view.Choreographer
import org.json.JSONObject

/** Dispatch the leading movement immediately; combine following samples at vsync.
 * Buttons/keys flush pending motion first. clear() cancels work across sessions.
 */
class FrameInput(private val send: (JSONObject) -> Unit) {
    private val choreographer = Choreographer.getInstance()
    private var pending: JSONObject? = null
    private var scheduled = false
    private val callback = Choreographer.FrameCallback {
        scheduled = false
        val value=pending;pending=null
        if(value!=null){send(value);schedule()}
    }
    fun offer(value: JSONObject) {
        val kind=value.optString("type")
        if(kind !in listOf("move","absolute","scroll_pixels")){flush();send(value);return}
        if(!scheduled){send(JSONObject(value.toString()));schedule();return}
        val old=pending
        if(old!=null && old.optString("type")==kind){
            if(kind=="absolute" && old.optInt("display",1)==value.optInt("display",1)){
                old.put("x",value.getDouble("x")).put("y",value.getDouble("y"));return
            }
            if(kind!="absolute"){
                val x=old.getDouble("dx")+value.getDouble("dx");val y=old.getDouble("dy")+value.getDouble("dy")
                if(kotlin.math.abs(x)<=2000 && kotlin.math.abs(y)<=2000){old.put("dx",x).put("dy",y);return}
            }
        }
        // A type/display change is an ordering barrier, not a reason to lose motion.
        if(old!=null)send(old)
        pending=JSONObject(value.toString())
    }
    private fun schedule(){if(!scheduled){scheduled=true;choreographer.postFrameCallback(callback)}}
    fun flush(){
        if(scheduled){choreographer.removeFrameCallback(callback);scheduled=false}
        val value=pending;pending=null
        if(value!=null)send(value)
    }
    fun clear(){pending=null;if(scheduled)choreographer.removeFrameCallback(callback);scheduled=false}
}
