package dev.computerremote

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

data class TrustedComputer(val id:String,val secret:String,val name:String,val address:String,val pin:String)

/** Credentials are encrypted with an app-private Android Keystore key. */
class TrustedComputers(context:Context,namespace:String="trusted_computers"){
    private val prefs=context.getSharedPreferences(namespace,Context.MODE_PRIVATE)
    private val alias="computer_remote_trust_$namespace"
    private fun key():SecretKey{
        val store=KeyStore.getInstance("AndroidKeyStore").apply{load(null)}
        (store.getKey(alias,null) as? SecretKey)?.let{return it}
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore").apply{
            init(KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
        }.generateKey()
    }
    @Synchronized fun list():List<TrustedComputer>{
        val encoded=prefs.getString("sealed",null)?:return emptyList()
        val bytes=Base64.decode(encoded,Base64.NO_WRAP)
        val cipher=Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE,key(),GCMParameterSpec(128,bytes.copyOfRange(0,12)))
        val values=JSONArray(String(cipher.doFinal(bytes.copyOfRange(12,bytes.size)),Charsets.UTF_8))
        return (0 until values.length()).map{index->val v=values.getJSONObject(index)
            TrustedComputer(v.getString("id"),v.getString("secret"),v.getString("name"),v.getString("address"),v.getString("pin"))}
    }
    private fun write(values:List<TrustedComputer>){
        val data=JSONArray()
        values.forEach{data.put(JSONObject().put("id",it.id).put("secret",it.secret).put("name",it.name).put("address",it.address).put("pin",it.pin))}
        val cipher=Cipher.getInstance("AES/GCM/NoPadding");cipher.init(Cipher.ENCRYPT_MODE,key())
        val sealed=cipher.iv+cipher.doFinal(data.toString().toByteArray(Charsets.UTF_8))
        check(prefs.edit().putString("sealed",Base64.encodeToString(sealed,Base64.NO_WRAP)).commit()){"Could not save computer securely"}
    }
    @Synchronized fun save(value:TrustedComputer)=write(list().filter{it.pin!=value.pin}+value)
    @Synchronized fun forget(id:String)=write(list().filter{it.id!=id})
    @Synchronized fun clear(){prefs.edit().clear().commit()}
}
