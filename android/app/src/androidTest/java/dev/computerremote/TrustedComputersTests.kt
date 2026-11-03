package dev.computerremote
import android.test.InstrumentationTestCase

@Suppress("DEPRECATION")
class TrustedComputersTests:InstrumentationTestCase(){
 fun testCredentialsAreEncryptedAndCanBeForgotten(){
  val context=instrumentation.targetContext
  val store=TrustedComputers(context,"trust_test")
  store.clear()
  val computer=TrustedComputer("id","secret-that-must-not-be-plaintext","Mac","10.0.2.2:8765","AB".repeat(32))
  store.save(computer)
  assertEquals(computer,TrustedComputers(context,"trust_test").list().single())
  val raw=context.getSharedPreferences("trust_test",0).getString("sealed","")!!
  assertFalse(raw.contains(computer.secret))
  store.forget(computer.id);assertTrue(store.list().isEmpty())
 }
}
