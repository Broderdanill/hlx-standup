package com.hlx.standup.server;

public final class NativeIdentityTest {
    static void expect(String expected,String login,String principal){
        if(!java.util.Objects.equals(expected,NativeIdentity.validated(login,principal)))throw new AssertionError("Invalid identity decision");
    }
    public static void main(String[] args){
        expect("dice","dice",null);expect("test_user","test_user",null);expect("test_user2","test_user2",null);
        expect("dice","dice","dice");expect(null,"dice","test_user");expect(null,"dice","DICE");
        expect(null,null,null);expect(null,"",null);expect(null,"$USER$",null);expect(null," dice",null);
        expect(null,"dice\n",null);expect(null,"a\u0000b",null);expect(null,"x".repeat(151),null);
        System.out.println("NativeIdentity: 13 validation checks PASS");
    }
}
