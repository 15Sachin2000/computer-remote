package dev.computerremote

import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.content.res.Configuration
import android.graphics.BitmapFactory
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognizerIntent
import android.text.InputType
import android.view.KeyEvent
import android.view.View
import android.view.WindowManager
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import org.json.JSONObject
import org.json.JSONArray
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import java.util.concurrent.Executors

class MainActivity : ComponentActivity(), SensorEventListener {
    private val qrScanner = registerForActivityResult(ScanContract()) { result ->
        val contents = result.contents ?: return@registerForActivityResult
        try {
            val details = PairingQr.parse(contents)
            prefs.edit().putString("address", details.address).apply()
            beginConnection(details.address, details.code, details.fingerprint)
        } catch (e: IllegalArgumentException) { showError(e.message ?: "Invalid pairing QR code") }
    }
    private lateinit var ui: Ui
    private lateinit var root: LinearLayout
    private lateinit var status: TextView
    private lateinit var content: LinearLayout
    private val handler = Handler(Looper.getMainLooper())
    private val network = Executors.newSingleThreadExecutor()
    private val frames = Executors.newSingleThreadExecutor()
    private val commands = CommandQueue()
    @Volatile private var api: RemoteApi? = null
    @Volatile private var resumed = false
    @Volatile private var streaming = false
    @Volatile private var fetching = false
    private var tab = "Remote"
    private var info = JSONObject()
    private var permissions = JSONObject()
    private var permissionNotice: TextView? = null
    private var permissionHelp: Button? = null
    private var preview: ControlSurface? = null
    private var trackpad: ControlSurface? = null
    private var keyboardEditor: LiveTypingEditor? = null
    private var display = 1
    private var previewEnabled = false
    private var fullPreview = false
    private var sensitivity = 1.5f
    private var frameWidth = 800
    private var frameRate = 60
    private var frameQuality = 50
    private var previewMode = 0
    private var scrollSensitivity = 1f
    private var mediaProfile = "auto"
    private var frameWindowStart = 0L
    private var frameCount = 0
    private var frameLatency = 0L
    private var frameEpoch = 0
    private var mediaFeedback: TextView? = null
    private var appsPanel: AppLibraryPanel?=null
    private var appsCache: JSONArray?=null
    @Volatile private var brightnessBusy=false
    private val frameInput by lazy { FrameInput { send(it) } }
    private var volumeSlides = false
    private var gyro = false
    private var lastGyro = 0L
    private var lastError = ""
    private var lastErrorTime = 0L
    private var lastFrameStatus = 0L
    private val desiredButtons = mutableSetOf<String>()
    private val trusted by lazy { TrustedComputers(this) }
    private var connectionEpoch=0
    private val prefs by lazy { getSharedPreferences("computer_remote", MODE_PRIVATE) }
    private val sensors by lazy { getSystemService(SENSOR_SERVICE) as SensorManager }
    private val heartbeat = object : Runnable {
        override fun run() {
            if (resumed && api != null) {
                send(JSONObject().put("type", "heartbeat").put("status", false).put("buttons", JSONArray(desiredButtons.toList())), quiet = true)
                val current=api!!
                network.execute {
                    runCatching { current.permissionStatus() }.getOrNull()?.optJSONObject("permissions")?.let { value ->
                        runOnUiThread { if(api===current)updatePermissions(value) }
                    }
                }
                handler.postDelayed(this, 1000)
            }
        }
    }
    private val ticker = object : Runnable {
        override fun run() {
            if (!resumed || !streaming || api == null) return
            if (fetching) { handler.postDelayed(this, 16); return }
            if (!permissions.optBoolean("screen",true)) {handler.postDelayed(this,500);return}
            fetching = true
            val current=api!!;val selected=display;val width=frameWidth;val quality=frameQuality
            val epoch=frameEpoch;val interval=1000L/frameRate
            frames.execute {
                val start=android.os.SystemClock.elapsedRealtime()
                try {
                    val bytes=current.bytes("/frame?display=$selected&width=$width&quality=$quality")
                    val bitmap=BitmapFactory.decodeByteArray(bytes,0,bytes.size)?:error("Invalid preview frame")
                    runOnUiThread {
                        if(api===current && epoch==frameEpoch && display==selected && streaming && resumed){
                            frameLatency=android.os.SystemClock.elapsedRealtime()-start
                            preview?.bitmap=bitmap
                            // Count distinct frames actually drawn, not just network responses.
                        }
                    }
                }catch(e:Exception){if(api===current && epoch==frameEpoch)showError(e.message?:"Screen preview unavailable",false)}
                finally {
                    val elapsed=android.os.SystemClock.elapsedRealtime()-start
                    runOnUiThread {
                        fetching=false
                        if(api===current && epoch==frameEpoch && streaming && resumed){
                            handler.removeCallbacks(this)
                            handler.postDelayed(this,(interval-elapsed).coerceAtLeast(0))
                        }
                    }
                }
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        sensitivity = prefs.getFloat("sensitivity", 1.5f)
        scrollSensitivity=prefs.getFloat("scrollSensitivity",1f)
        mediaProfile=prefs.getString("mediaProfile","auto")?:"auto"
        setPreviewMode(prefs.getInt("previewMode",0),false)
        onBackPressedDispatcher.addCallback(this,object:OnBackPressedCallback(true){
            override fun handleOnBackPressed(){
                if(api==null){finish();return}
                if(tab!="Remote"){frameInput.clear();send(JSONObject().put("type","release"));tab="Remote";showControls()}
                else AlertDialog.Builder(this@MainActivity).setTitle("Disconnect from computer?")
                    .setMessage("You can reconnect using the QR code.").setNegativeButton("Stay connected",null)
                    .setPositiveButton("Disconnect"){_,_->disconnect()}.show()
            }
        })
        ui = Ui(this, prefs.getBoolean("light", false))
        showPairing()
    }

    private fun shell(subtitle: String) {
        root = ui.column().apply { setPadding(ui.dp(20), ui.dp(12), ui.dp(20), ui.dp(8)); setBackgroundColor(ui.background) }
        val compact=api!=null && resources.configuration.screenHeightDp<500
        status=ui.label(subtitle,12f,ui.muted).apply{maxLines=if(compact)1 else 2;ellipsize=android.text.TextUtils.TruncateAt.END}
        val brand=ui.row()
        brand.addView(if(compact)status else ui.label("Computer Remote",16f,ui.accent),LinearLayout.LayoutParams(0,-2,1f))
        if(compact)brand.addView(ui.button("‹ Back"){key("browser_back")}.apply{contentDescription="Computer/browser Back"},LinearLayout.LayoutParams(ui.dp(80),ui.dp(48)))
        if(api!=null)brand.addView(ui.button("Disconnect"){disconnect()}.apply{textSize=11f},LinearLayout.LayoutParams(ui.dp(88),ui.dp(48)))
        ui.add(root,brand)
        if(!compact)ui.add(root,status)
        permissionNotice = null; permissionHelp = null
        if (api != null) {
            permissionNotice = ui.label("", 13f, ui.accent)
            ui.add(root, permissionNotice!!)
            permissionHelp = ui.button("Fix permissions on Mac") {
                val feature = if (!permissions.optBoolean("input", true)) "input" else "screen"
                send(JSONObject().put("type", "permission_help").put("feature", feature)) {
                    toast("On your Mac, follow the Grant Access checklist in Computer Remote.")
                }
            }
            ui.add(root, permissionHelp!!)
            updatePermissions(permissions)
        }
        setContentView(root)
    }

    private fun showPairing() {
        shell("Connect on the same Wi-Fi")
        val scroll = ScrollView(this)
        val body = ui.column()
        scroll.addView(body); root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        ui.add(body, ui.label("Your computer.\nOne simple remote.", 30f))
        ui.add(body, ui.label("Your Mac or PC. Your big screen.\nOne remote, right here on your phone.", 16f, ui.muted))
        ui.add(body, ui.label("Open Computer Remote on your computer", 17f))
        ui.add(body, ui.label("Connect both devices to the same Wi-Fi, then scan the QR code on your computer.", 14f, ui.muted))
        ui.add(body, ui.button("▦   Scan computer QR code", true) {
            qrScanner.launch(QrCaptureActivity.options())
        }, 60)
        val remembered=try{trusted.list()}catch(e:Exception){emptyList()}
        if(remembered.isNotEmpty()){
            ui.add(body,ui.label("Remembered computers",18f))
            remembered.forEach{computer->
                ui.add(body,ui.label(computer.name,16f))
                ui.buttons(body,"Connect" to {resumeComputer(computer)},"Forget" to {forgetComputer(computer)},"Address" to {
                    val field=ui.field("Computer address",computer.address)
                    AlertDialog.Builder(this).setTitle("Update computer address").setView(field)
                        .setNegativeButton("Cancel",null).setPositiveButton("Save"){_,_->
                            try{trusted.save(computer.copy(address=RemoteApi.normalizeAddress(field.text.toString())));showPairing()}
                            catch(e:Exception){showError(e.message?:"Invalid address")}
                        }.show()
                })
            }
        }
        val manual = ui.column().apply { visibility = View.GONE }
        val manualToggle = ui.button("Enter address and code manually") {
            manual.visibility = if (manual.visibility == View.GONE) View.VISIBLE else View.GONE
        }
        ui.add(body, manualToggle)
        ui.add(manual, ui.label("Manual connection", 18f))
        ui.add(manual, ui.label("Use this if you can’t scan the QR code.", 13f, ui.muted))
        val host = ui.field("Computer address, e.g. 192.168.1.20:8765", prefs.getString("address", "") ?: "")
        host.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
        ui.add(manual, host)
        val code = ui.field("Six-digit pairing code")
        code.inputType = InputType.TYPE_CLASS_NUMBER
        ui.add(manual, code)
        val connect = ui.button("Connect to computer") {}
        connect.setOnClickListener {
            val address = try { RemoteApi.normalizeAddress(host.text.toString()) } catch (e: Exception) { showError(e.message!!); return@setOnClickListener }
            val pairingCode = code.text.toString().trim()
            if (!pairingCode.matches(Regex("[0-9]{6}"))) { showError("Enter the six-digit code from your computer."); return@setOnClickListener }
            beginConnection(address, pairingCode)
        }
        ui.add(manual, connect)
        ui.add(body, manual)
        ui.add(body, ui.label("Local & encrypted", 12f, ui.accent))
        ui.add(body, ui.label("Encrypted on your local network. No accounts.\nNo cloud relay. No subscription.", 14f, ui.muted))
        ui.add(body, ui.button("Setup help") {
            AlertDialog.Builder(this).setTitle("Getting connected")
                .setMessage("Open Computer Remote on your computer and scan its QR code. Allow port 8765 on your private network if prompted.\n\nOn Mac, use the permission buttons in Computer Remote to enable Accessibility. Screen Recording is optional and only needed for preview.\n\nGuest Wi-Fi may block device-to-device connections.")
                .setPositiveButton("Got it", null).show()
        })
    }

    private fun beginConnection(address: String, code: String, qrFingerprint: String? = null) {
        val epoch=++connectionEpoch
        status.text = "Checking the desktop certificate…"
        network.execute {
            try {
                val fingerprint = RemoteApi.probe(address)
                runOnUiThread {
                    if(connectionEpoch!=epoch)return@runOnUiThread
                    if (qrFingerprint != null && !qrFingerprint.equals(fingerprint, ignoreCase = true)) {
                        showError("This QR code belongs to a different computer certificate. Scan the code shown by the computer you want to control.")
                        return@runOnUiThread
                    }
                    val stored = prefs.getString("pin:$address", null)
                    if (stored == fingerprint || qrFingerprint == fingerprint) pair(address, fingerprint, code,epoch)
                    else AlertDialog.Builder(this)
                        .setTitle(if (stored == null) "Verify your computer" else "Computer identity changed")
                        .setMessage("Compare this entire SHA-256 fingerprint with the desktop companion before continuing:\n\n${fingerprint.chunked(8).joinToString(" ")}\n\nOnly trust it if every group matches.")
                        .setNegativeButton("Cancel") { _, _ -> status.text = "Pairing cancelled" }
                        .setPositiveButton("Matches — pair") { _, _ -> pair(address, fingerprint, code,epoch) }.show()
                }
            } catch (e: Exception) { showError("Cannot connect: ${e.message}") }
        }
    }

    private fun pair(address: String, fingerprint: String, code: String, epoch:Int) {
        if(connectionEpoch!=epoch)return
        status.text = "Pairing…"
        network.execute {
            if(connectionEpoch!=epoch)return@execute
            try {
                val client = RemoteApi(address, fingerprint)
                val paired=client.json("/pair",JSONObject().put("code",code).put("device",android.os.Build.MODEL).put("remember",true))
                client.token=paired.getString("token")
                val details = client.json("/info")
                startInput(client)
                if(connectionEpoch!=epoch){client.closeInput();runCatching{client.json("/disconnect",JSONObject())};return@execute}
                paired.optJSONObject("remember")?.let{saved->
                    trusted.save(TrustedComputer(saved.getString("id"),saved.getString("secret"),details.getString("name"),address,fingerprint))
                }
                runOnUiThread {
                    if(connectionEpoch!=epoch){discardConnection(client);return@runOnUiThread}
                    api = client; info = details; display = 1;appsCache=null
                    previewEnabled = false; fullPreview = false
                    permissions = details.optJSONObject("permissions") ?: JSONObject()
                    prefs.edit().putString("address", address).putString("pin:$address", fingerprint).apply()
                    window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                    showControls(); handler.removeCallbacks(heartbeat); handler.post(heartbeat)
                }
            } catch (e: Exception) { showError(e.message ?: "Pairing failed") }
        }
    }

    private fun discardConnection(client:RemoteApi){
        client.closeInput()
        Thread({runCatching{client.json("/disconnect",JSONObject())}},"remote-disconnect").apply{isDaemon=true;start()}
    }
    private fun resumeComputer(computer:TrustedComputer){
        val epoch=++connectionEpoch
        status.text="Connecting to ${computer.name}…"
        network.execute{
            try{
                fun attempt(address:String):RemoteApi=RemoteApi(address,computer.pin).apply{
                    token=json("/resume",JSONObject().put("id",computer.id).put("secret",computer.secret)).getString("token")
                }
                val client=try{attempt(computer.address)}catch(first:Exception){
                    if(first is IllegalStateException)throw first
                    val found=ComputerDiscovery(this@MainActivity).find(computer.pin)?:throw first
                    attempt(found).also{trusted.save(computer.copy(address=found))}
                }
                val details=client.json("/info")
                startInput(client)
                if(connectionEpoch!=epoch){client.closeInput();runCatching{client.json("/disconnect",JSONObject())};return@execute}
                runOnUiThread{
                    if(connectionEpoch!=epoch||isFinishing){discardConnection(client);return@runOnUiThread}
                    api=client;info=details;display=1;appsCache=null;previewEnabled=false;fullPreview=false
                    permissions=details.optJSONObject("permissions")?:JSONObject()
                    window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                    showControls();handler.removeCallbacks(heartbeat);handler.post(heartbeat)
                }
            }catch(e:Exception){if(connectionEpoch==epoch)showError("Could not reconnect: ${e.message}. Check that the companion is running; update its address if needed.")}
        }
    }
    private fun forgetComputer(computer:TrustedComputer){
        AlertDialog.Builder(this).setTitle("Forget ${computer.name}?")
            .setMessage("This phone will need to pair again. If the computer is offline, revoke this phone from its Remembered phones menu too.")
            .setNegativeButton("Cancel",null).setPositiveButton("Forget"){_,_->
                connectionEpoch++
                network.execute{
                    runCatching{RemoteApi(computer.address,computer.pin).json("/trusted/forget",JSONObject().put("id",computer.id).put("secret",computer.secret))}
                    trusted.forget(computer.id)
                    runOnUiThread{if(api==null&&!isFinishing&&!isDestroyed)showPairing()}
                }
            }.show()
    }

    private fun showControls() {
        frameEpoch++;frameWindowStart=0;frameCount=0;mediaFeedback=null;appsPanel=null
        streaming = false; handler.removeCallbacks(ticker); preview = null; trackpad = null; keyboardEditor = null; lastFrameStatus = 0
        shell("● ${if (info.optBoolean("demo")) "DEMO · generated display" else "Connected · encrypted Wi-Fi"}")
        val heading=ui.row()
        heading.addView(ui.label(if(tab=="Remote") "${info.optString("name","Computer")}" else tab,20f),LinearLayout.LayoutParams(0,-2,1f))
        heading.addView(ui.button("‹ Back"){key("browser_back")}.apply{contentDescription="Computer/browser Back";textSize=12f},LinearLayout.LayoutParams(ui.dp(80),ui.dp(48)))
        if(resources.configuration.screenHeightDp>=500)ui.add(root,heading)
        content = ui.column()
        if (tab == "Remote" || tab == "Apps") root.addView(content, LinearLayout.LayoutParams(-1, 0, 1f))
        else {
            val scroll = ScrollView(this); scroll.addView(content)
            root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        }
        when (tab) { "Remote" -> remote(); "Keyboard" -> keyboard(); "Media" -> media(); "Apps" -> appLibrary(); else -> tools() }
        val nav = ui.row()
        listOf("Remote", "Keyboard", "Media", "Apps", "Tools").forEach { title ->
            nav.addView(ui.button(title, tab == title) { send(JSONObject().put("type", "release")); tab = title; showControls() }.apply {
                textSize=12f;isSingleLine=true;contentDescription=title
                setPadding(ui.dp(4),0,ui.dp(4),0)
            },
                LinearLayout.LayoutParams(0, ui.dp(48), 1f).apply { setMargins(ui.dp(2), ui.dp(8), ui.dp(2), 0) })
        }
        if(!(tab=="Remote" && fullPreview && resources.configuration.screenHeightDp<500))root.addView(nav)
    }

    private fun remote() {
        ui.buttons(content,"‹ Back" to {key("browser_back")},"Pointer & scrolling" to {tab="Tools";showControls()})
        val displays = info.getJSONArray("displays")
        val spinner = Spinner(this)
        val labels = (0 until displays.length()).map { val d = displays.getJSONObject(it); "${d.getString("name")} · ${d.getInt("width")} × ${d.getInt("height")}" }
        spinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, labels)
        spinner.setSelection(display - 1)
        spinner.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onNothingSelected(parent: AdapterView<*>?) {}
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) { display = position + 1; preview?.displayId = display; preview?.bitmap = null }
        }
        val compact=resources.configuration.screenHeightDp<500
        if(previewEnabled && compact){
            val toolbar=ui.row()
            toolbar.addView(spinner,LinearLayout.LayoutParams(0,ui.dp(48),1f))
            toolbar.addView(ui.button("Hide"){previewEnabled=false;fullPreview=false;showControls()},LinearLayout.LayoutParams(ui.dp(64),ui.dp(48)))
            toolbar.addView(ui.button(if(fullPreview)"Split" else "Expand"){fullPreview=!fullPreview;showControls()},LinearLayout.LayoutParams(ui.dp(76),ui.dp(48)))
            ui.add(content,toolbar)
        }else if(previewEnabled){
            ui.add(content,spinner,36)
            ui.buttons(content,"Hide preview" to {previewEnabled=false;fullPreview=false;showControls()},
                (if(fullPreview)"Split view" else "Large preview") to {fullPreview=!fullPreview;showControls()})
        }else ui.add(content,ui.button("Enable screen preview (optional)"){enablePreview()})
        val surfaces=if(compact)ui.row() else ui.column()
        ui.add(content,surfaces,0,1f)
        fun surface(view:View,weight:Float){
            surfaces.addView(view,LinearLayout.LayoutParams(if(compact)0 else -1,if(compact)-1 else 0,weight).apply{
                if(compact)marginEnd=ui.dp(6) else bottomMargin=ui.dp(8)
            })
        }
        if (previewEnabled) {
            preview = ControlSurface(this, true, ::sendCommand).apply {
                displayId = this@MainActivity.display
                scrollSensitivity=this@MainActivity.scrollSensitivity
                onFrameDrawn = {
                    val now=android.os.SystemClock.elapsedRealtime()
                    if(frameWindowStart==0L)frameWindowStart=now
                    frameCount++
                    if(now-frameWindowStart>=1000){
                        val fps=frameCount*1000.0/(now-frameWindowStart)
                        status.text="${if(info.optBoolean("demo"))"Demo" else "Connected"} · $frameLatency ms · ${"%.0f".format(fps)} fps · Display ${this@MainActivity.display}"
                        frameCount=0;frameWindowStart=now
                    }
                }
                unavailableMessage = if (!permissions.optBoolean("screen", true)) "Enable screen preview on your Mac" else null
            }
            surface(preview!!,if(fullPreview)1f else .52f)
            streaming = true; handler.post(ticker)
        }
        if (!fullPreview || !previewEnabled) {
            trackpad = ControlSurface(this, false, ::sendCommand).apply { sensitivity = this@MainActivity.sensitivity;scrollSensitivity=this@MainActivity.scrollSensitivity }
            surface(trackpad!!,if(previewEnabled).48f else 1f)
        }
        if(!(compact && fullPreview))ui.buttons(content, "Left click" to { click("left") }, "Right click" to { click("right") }, "Scroll ↕" to {
            AlertDialog.Builder(this).setTitle("Scroll & drag").setMessage("Use two fingers on the trackpad to scroll. Hold one finger still, then move to drag.\n\nOn the preview, touch and move to drag directly. Lift to release.").setPositiveButton("Got it", null).show()
        })
    }

    private fun enablePreview() {
        if (permissions.optBoolean("screen", true)) {
            previewEnabled = true; showControls(); return
        }
        AlertDialog.Builder(this).setTitle("Enable live screen preview?")
            .setMessage("Preview shows your computer screen on this phone. It needs Screen Recording access on your Mac. Mouse and keyboard work without it.")
            .setNegativeButton("Keep trackpad only", null)
            .setPositiveButton("Set up preview") { _, _ ->
                previewEnabled = true
                send(JSONObject().put("type", "permission_help").put("feature", "screen"))
                showControls()
            }.show()
    }

    private fun keyboard() {
        ui.add(content, ui.label("Live keyboard", 18f))
        ui.add(content, ui.label("Click a text field on your computer, then type below.", 14f, ui.muted))
        val text = ui.field("Type here to control your computer keyboard")
        text.contentDescription = "Computer keyboard input"
        text.setSingleLine(false); text.minLines = 3; text.maxLines = 6
        text.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
        val editor = LiveTypingEditor(text, ::sendCommand)
        keyboardEditor = editor
        val action = ui.button("Clear phone text") {
            if (!editor.live) send(JSONObject().put("type", "text").put("text", text.text.toString()))
            editor.clear()
        }
        val live = Switch(this).apply {
            this.text = "Live typing"; isChecked = true; setTextColor(ui.text)
            setOnCheckedChangeListener { _, enabled ->
                editor.clear(); editor.live = enabled
                action.text = if (enabled) "Clear phone text" else "Send text"
            }
        }
        ui.add(content, live); ui.add(content, text); ui.add(content, action)
        ui.add(content, ui.button("Voice input") { editor.clear(); voice() })
        ui.add(content, ui.label("ESSENTIAL KEYS", 12f, ui.accent))
        keyRow("Esc" to "esc", "Tab" to "tab", "Enter" to "enter", "⌫" to "backspace")
        keyRow("New line (Shift+Enter)" to "new_line")
        keyRow("←" to "left", "↑" to "up", "↓" to "down", "→" to "right")
        keyRow("Copy" to "copy", "Paste" to "paste", "Cut" to "cut")
        keyRow("Select all" to "select_all", "Undo" to "undo", "Space" to "space")
        ui.add(content, ui.label("CLIPBOARD · TEXT ONLY", 12f, ui.accent))
        ui.buttons(content, "Phone → PC" to {
            val clipboard = getSystemService(CLIPBOARD_SERVICE) as ClipboardManager
            val value = clipboard.primaryClip?.getItemAt(0)?.coerceToText(this)?.toString().orEmpty()
            send(JSONObject().put("type", "clipboard_set").put("text", value)) { toast("Copied to computer") }
        }, "PC → Phone" to {
            send(JSONObject().put("type", "clipboard_get")) { result ->
                (getSystemService(CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(ClipData.newPlainText("Computer", result.optString("text")))
                toast("Copied to phone")
            }
        })
    }

    private fun media() {
        ui.add(content,MediaPanel(ui,mediaProfile,{ value -> mediaProfile=value;prefs.edit().putString("mediaProfile",value).apply() },::mediaKey,{key("browser_back")}).create())
        mediaFeedback=ui.label("Ready for your player",12f,ui.muted)
        ui.add(content,mediaFeedback!!)
    }

    private fun setPreviewMode(mode:Int,persist:Boolean=true) {
        previewMode=mode.coerceIn(0,2)
        frameRate=if(previewMode==0)60 else 30
        frameWidth=when(previewMode){0->800;1->1280;else->1600}
        frameQuality=if(previewMode==0)50 else 65
        if(persist)prefs.edit().putInt("previewMode",previewMode).apply()
    }

    private fun appLibrary(){
        val panel=AppLibraryPanel(ui,{identity->
            send(JSONObject().put("type","launch_app").put("id",identity)){result->toast(result.optString("message","Opening app"))}
        },{fetchApps(true)})
        appsPanel=panel;ui.add(content,panel.view,0,1f)
        val cached=appsCache
        if(cached!=null)panel.showApps(cached)else fetchApps(false)
    }
    private fun fetchApps(refresh:Boolean){
        val current=api?:return;val panel=appsPanel?:return
        panel.loading()
        network.execute{
            try{
                val values=current.json(if(refresh)"/apps?refresh=1" else "/apps").getJSONArray("apps")
                runOnUiThread{
                    if(api===current){appsCache=values;if(appsPanel===panel)panel.showApps(values)}
                }
            }catch(e:Exception){runOnUiThread{if(api===current && appsPanel===panel)panel.error(e.message?:"Could not load apps. Tap Refresh.")}}
        }
    }

    private fun tools() {
        fun section(title:String){ui.add(content,ui.label(title,18f))}
        fun slider(title:String,value:Float,change:(Float)->Unit){
            val label=ui.label("$title · ${"%.1f".format(value)}×",13f,ui.muted);ui.add(content,label)
            ui.add(content,SeekBar(this).apply{
                max=55;progress=((value-.5f)*10).toInt()
                setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener{
                    override fun onProgressChanged(bar:SeekBar?,position:Int,user:Boolean){if(user){val next=.5f+position/10f;label.text="$title · ${"%.1f".format(next)}×";change(next)}}
                    override fun onStartTrackingTouch(bar:SeekBar?){}
                    override fun onStopTrackingTouch(bar:SeekBar?){}
                })
            })
        }
        section("Computer brightness")
        ui.buttons(content,"Brightness −" to {brightness("down")},"Brightness +" to {brightness("up")})
        ui.add(content,ui.label("For supported built-in displays. Use your TV or external monitor’s controls for its brightness.",12f,ui.muted))
        section("Navigation & apps")
        keyRow("‹ Back" to "browser_back","Forward ›" to "browser_forward")
        keyRow("Switch app" to "switch_app","Show desktop" to "show_desktop")
        ui.buttons(content,"Browser" to {launch("browser")},"Files" to {launch("files")},"Calculator" to {launch("calculator")})
        section("Pointer & scrolling")
        slider("Pointer speed",sensitivity){value->sensitivity=value;prefs.edit().putFloat("sensitivity",value).apply()}
        slider("Scroll speed",scrollSensitivity){value->scrollSensitivity=value;prefs.edit().putFloat("scrollSensitivity",value).apply()}
        ui.add(content,Switch(this).apply{
            text="Air mouse";setTextColor(ui.text);isChecked=gyro
            isEnabled=sensors.getDefaultSensor(Sensor.TYPE_GYROSCOPE)!=null
            setOnCheckedChangeListener{_,enabled->gyro=enabled;updateGyro()}
        })
        section("Screen preview")
        ui.add(content,ui.spinner(listOf("Fast · 60 fps target","Balanced · 30 fps target","Sharp · 30 fps target"),previewMode){setPreviewMode(it)},48)
        ui.add(content,ui.label("Actual FPS appears above the preview. It depends on your computer and Wi-Fi. Fast uses a smaller image to keep latency low.",12f,ui.muted))
        ui.add(content,ui.button("Use ${if(ui.light)"dark" else "light"} appearance"){
            prefs.edit().putBoolean("light",!ui.light).apply();ui=Ui(this,!ui.light);showControls()
        })
        section("Presentation")
        keyRow("Previous slide" to "page_up","Next slide" to "page_down")
        keyRow("Start (F5)" to "f5","Exit (Esc)" to "esc","Black screen" to "b")
        ui.add(content,Switch(this).apply{
            text="Volume buttons change slides";setTextColor(ui.text);isChecked=volumeSlides
            setOnCheckedChangeListener{_,enabled->volumeSlides=enabled}
        })
        section("Power")
        ui.buttons(content,"Lock" to {power("lock")},"Sleep" to {power("sleep")},"Log out" to {power("logoff")})
        ui.buttons(content,"Restart" to {power("restart")},"Shut down" to {power("shutdown")})
        ui.add(content,ui.label("Computer Remote 0.9 · ${info.optString("platform")}\n${api?.address}",12f,ui.muted))
    }

    private fun brightness(direction:String){
        val current=api?:return
        if(brightnessBusy){toast("Brightness request in progress");return}
        brightnessBusy=true
        // Do not queue a multi-second display API call ahead of pointer events.
        network.execute{
            try{
                if(api!==current)return@execute
                val result=current.json("/command",JSONObject().put("type","brightness").put("direction",direction))
                if(api===current)runOnUiThread{toast(result.optString("message","Brightness command sent"))}
            }catch(e:Exception){if(api===current)showError(e.message?:"Brightness unavailable")}
            finally{brightnessBusy=false}
        }
    }

    private fun keyRow(vararg keys: Pair<String, String>) = ui.buttons(content, *keys.map { (label, key) -> label to { if (key == "b") send(JSONObject().put("type", "text").put("text", "b")) else key(key) } }.toTypedArray())
    private fun key(value: String) {
        keyboardEditor?.clear()
        send(JSONObject().put("type", "key").put("key", value))
    }
    private fun mediaKey(value: String) {
        send(JSONObject().put("type","media").put("action",value).put("profile",mediaProfile)) { result ->
            mediaFeedback?.text=result.optString("message","Command sent to computer")
        }
    }
    private fun click(value: String) = send(JSONObject().put("type", "button").put("button", value).put("state", "click"))
    private fun launch(value: String) = send(JSONObject().put("type", "launch").put("app", value))
    private fun power(value: String) {
        AlertDialog.Builder(this).setTitle("${value.replaceFirstChar { it.uppercase() }} computer?")
            .setMessage("This affects your computer and may end your connection. Save any work first.")
            .setNegativeButton("Cancel", null).setPositiveButton("Confirm") { _, _ -> send(JSONObject().put("type", "power").put("action", value).put("confirmed", true)) }.show()
    }
    private fun sendCommand(command: JSONObject) { frameInput.offer(command) }
    private fun updatePermissions(value: JSONObject) {
        permissions = value
        val missing = mutableListOf<String>()
        if (!value.optBoolean("input", true)) missing.add("mouse & keyboard")
        if (previewEnabled && !value.optBoolean("screen", true)) missing.add("screen preview")
        val visibility = if (missing.isEmpty()) View.GONE else View.VISIBLE
        val notice = "Mac setup needed: ${missing.joinToString(" and ")}."
        if (permissionNotice?.text?.toString() != notice) permissionNotice?.text = notice
        permissionNotice?.visibility = visibility
        permissionHelp?.visibility = visibility
        preview?.unavailableMessage = if (!value.optBoolean("screen", true)) "Enable screen preview on your Mac" else null
        if (!value.optBoolean("screen", true)) preview?.bitmap = null
        if (!value.optBoolean("input", true)) desiredButtons.clear()
    }
    private fun send(command: JSONObject, quiet: Boolean = false, done: ((JSONObject) -> Unit)? = null) {
        if(command.optString("type") !in listOf("move","absolute","scroll_pixels"))frameInput.flush()
        if (!permissions.optBoolean("input", true) && command.optString("type") in
            listOf("move", "absolute", "button", "scroll", "scroll_pixels", "brightness", "text", "text_edit", "key", "media", "launch", "launch_app", "power")) return
        when (command.optString("type")) {
            "release" -> desiredButtons.clear()
            "button" -> when (command.optString("state")) {
                "down" -> desiredButtons.add(command.getString("button"))
                "up" -> desiredButtons.remove(command.getString("button"))
            }
        }
        val current = api ?: return
        try {
            commands.submit(current, command) { queued ->
                if (api !== current) return@submit
                try {
                    val streamed=current.stream(queued) { result ->
                        if(result.has("error") || done!=null)runOnUiThread {
                            if(api===current){
                                if(result.has("error")){if(!quiet)showError(result.optString("error"))}
                                else done?.invoke(result)
                            }
                        }
                    }
                    if(!streamed){val result=current.json("/command",queued);if(done!=null)runOnUiThread{if(api===current)done(result)}}
                }
                catch(e:Exception){
                    if(e is RemoteFailure && e.status==403)runOnUiThread{
                        if(api===current){disconnect();showError("Session ended. Tap Connect, or pair again if this phone was revoked.")}
                    }else if(!quiet)showError(e.message?:"Command failed")
                }
            }
        } catch (_: java.util.concurrent.RejectedExecutionException) { showError("Connection is too slow. Lift your fingers and reconnect.") }
    }

    private fun startInput(client: RemoteApi) {
        client.openInput { message -> runOnUiThread { if(api===client){disconnect();showError(message)} } }
    }

    private fun disconnect() {
        connectionEpoch++
        val current = api
        current?.closeInput()
        streaming = false; gyro = false; updateGyro(); handler.removeCallbacks(ticker); handler.removeCallbacks(heartbeat)
        frameInput.clear();frameEpoch++;commands.clear(); desiredButtons.clear(); api = null;appsCache=null
        if (current != null) network.execute { runCatching { current.json("/disconnect", JSONObject()) } }
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        showPairing()
    }
    private fun showError(message: String, showToast: Boolean = true) = runOnUiThread {
        if (isFinishing || isDestroyed) return@runOnUiThread
        if (status.text.toString() != message) status.text = message
        if (showToast && (message != lastError || System.currentTimeMillis() - lastErrorTime > 5000)) {
            toast(message); lastError = message; lastErrorTime = System.currentTimeMillis()
        }
    }
    private fun toast(message: String) = Toast.makeText(this, message, Toast.LENGTH_LONG).show()
    private fun voice() {
        try { startActivityForResult(Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM).putExtra(RecognizerIntent.EXTRA_PROMPT, "Speak to type on your computer"), 42) }
        catch (_: Exception) { showError("No speech recognition provider is installed on this phone.") }
    }
    @Deprecated("Platform callback")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 42 && resultCode == RESULT_OK) data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull()?.let { send(JSONObject().put("type", "text").put("text", it)) }
    }
    private fun updateGyro() {
        sensors.unregisterListener(this)
        if (gyro && resumed && api != null) sensors.getDefaultSensor(Sensor.TYPE_GYROSCOPE)?.let { sensors.registerListener(this, it, SensorManager.SENSOR_DELAY_GAME) }
    }
    override fun onSensorChanged(event: SensorEvent) {
        if (event.timestamp - lastGyro < 30_000_000) return
        lastGyro = event.timestamp
        send(JSONObject().put("type", "move").put("dx", (-event.values[1] * 22 * sensitivity).coerceIn(-500f, 500f).toDouble()).put("dy", (-event.values[0] * 22 * sensitivity).coerceIn(-500f, 500f).toDouble()))
    }
    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}
    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        if (api != null && keyCode in listOf(KeyEvent.KEYCODE_VOLUME_UP, KeyEvent.KEYCODE_VOLUME_DOWN)) {
            val up = keyCode == KeyEvent.KEYCODE_VOLUME_UP
            if (volumeSlides) key(if (up) "page_up" else "page_down") else mediaKey(if (up) "volume_up" else "volume_down")
            return true
        }
        return super.onKeyDown(keyCode, event)
    }
    override fun onKeyUp(keyCode: Int, event: KeyEvent?): Boolean {
        if (api != null && keyCode in listOf(KeyEvent.KEYCODE_VOLUME_UP, KeyEvent.KEYCODE_VOLUME_DOWN)) return true
        return super.onKeyUp(keyCode, event)
    }
    override fun onConfigurationChanged(configuration:Configuration){
        super.onConfigurationChanged(configuration)
        preview?.cancelGesture();trackpad?.cancelGesture();frameInput.clear()
        if(api!=null){send(JSONObject().put("type","release"));showControls()}else showPairing()
    }
    override fun onResume() {
        super.onResume(); resumed = true; updateGyro()
        handler.removeCallbacks(heartbeat); handler.post(heartbeat)
        handler.removeCallbacks(ticker); if (streaming) handler.post(ticker)
    }
    override fun onPause() {
        preview?.cancelGesture();trackpad?.cancelGesture()
        resumed = false; handler.removeCallbacks(ticker); handler.removeCallbacks(heartbeat); sensors.unregisterListener(this)
        frameInput.clear();frameEpoch++;commands.clear(); send(JSONObject().put("type", "release"), quiet = true)
        super.onPause()
    }
    override fun onDestroy() {
        connectionEpoch++
        handler.removeCallbacksAndMessages(null)
        api?.let { client -> network.execute { runCatching { client.json("/disconnect", JSONObject()) } } }
        frameInput.clear();api?.closeInput();api = null; commands.shutdown(); frames.shutdown(); network.shutdown()
        super.onDestroy()
    }
}
