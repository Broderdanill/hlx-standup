package com.hlx.standup.server;
import java.util.*;
import static com.hlx.standup.server.RosterAccess.*;
public class RosterAccessTest {
 public static void main(String[] args){
  int n=0;List<Member> a=List.of(new Member(0,"1","alice","P1","r1","T","P1"),new Member(1,"2","bob","P1","r1","T","P1"));
  if(!allows("alice","T","P1","P1","r1",2,a))throw new AssertionError("member");n++;
  if(allows("charlie","T","P1","P1","r1",2,a))throw new AssertionError("outsider");n++;
  if(allows("alice","T","P2","P2","r1",2,a))throw new AssertionError("cross-profile");n++;
  if(allows("alice","T","P1","P1","r2",2,a))throw new AssertionError("old revision");n++;
  if(allows("alice","T","P1","P1","r1",3,a))throw new AssertionError("incomplete");n++;
  if(allows("alice","T","P1","P1","r1",0,List.of()))throw new AssertionError("explicit empty");n++;
  if(allows("alice","T","P1","P1","r1",2,List.of(a.get(0),a.get(0))))throw new AssertionError("duplicate");n++;
  if(!allows("alice","T","","T","r3",1,List.of(new Member(0,"1","alice","T","r3","T",""))))throw new AssertionError("legacy native team inheritance");n++;
  if(allows("alice","T","P1","P1","r1",1,List.of(new Member(0,"1","alice","P1","r1","other","P1"))))throw new AssertionError("wrong team");n++;
  if(!readers("T","P1","P1","r1",2,a).orElseThrow().equals(Set.of("alice","bob")))throw new AssertionError("reader set");n++;
  if(readers("T","P1","P1","r1",3,a).isPresent())throw new AssertionError("corrupt set");n++;
  if(!readers("T","P1","P1","r1",0,List.of()).orElseThrow().isEmpty())throw new AssertionError("valid empty roster");n++;
  System.out.println("PASS native roster authorization: "+n+" checks");
 }
}
