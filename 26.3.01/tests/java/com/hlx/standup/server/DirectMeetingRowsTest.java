package com.hlx.standup.server;
import java.util.*;
import static com.hlx.standup.server.DirectMeetingRows.*;
import static com.hlx.standup.server.DirectMeetingState.*;
import static com.hlx.standup.server.DirectMeetingStateTest.*;
public final class DirectMeetingRowsTest {
    static Map<Integer,String> edit(Map<Integer,String> row,int field,String value){var copy=new HashMap<>(row);if(value==null)copy.remove(field);else copy.put(field,value);return copy;}
    static Rows header(Rows r,int f,String v){return new Rows(edit(r.header(),f,v),r.participants(),r.questions(),r.help());}
    static Rows participant(Rows r,int f,String v){var p=new ArrayList<>(r.participants());p.set(0,edit(p.get(0),f,v));return new Rows(r.header(),p,r.questions(),r.help());}
    public static void main(String[] args){long n=1797243012345L;var s=start(I,"test_user",DirectMeetingStateTest.START,n,M);var r=encodeRows(s);yes(decodeRows(r).equals(s));yes(r.header().get(DirectMeetingRows.START).equals("1797243012"));yes(r.header().get(START_MS).equals("345"));yes(r.header().get(PAUSED).equals("0"));yes(!r.header().containsKey(536871090));
        var p=change(s,"test_user","R1","pause",Map.of(),n+1234);var rp=encodeRows(p);yes(decodeRows(rp).equals(p));yes(rp.header().get(KEY).equals(r.header().get(KEY)));yes(rp.participants().get(0).get(KEY).equals(r.participants().get(0).get(KEY)));yes(rp.participants().get(0).get(ELAPSED).equals("1234"));yes(rp.participants().get(0).get(SECONDS).equals("1"));yes(rp.header().get(SINCE).isEmpty());
        var help=change(p,"test_user2","R2","topic",Map.of("kind","help","text","Support","speakerId","P2"),n+2000);var rh=encodeRows(help);yes(decodeRows(rh).equals(help));yes(rh.help().size()==1);yes(rh.help().get(0).get(SCOPE).equals(rh.header().get(KEY)));
        var ended=change(help,"test_user","R3","end",Map.of(),n+2345);yes(decodeRows(encodeRows(ended)).equals(ended));
        denies(()->decodeRows(header(r,CAT,"MEETING_STATE")));denies(()->decodeRows(header(r,KEY,"other")));denies(()->decodeRows(header(r,STATUS,"Ended")));denies(()->decodeRows(header(r,START_MS,"1000")));denies(()->decodeRows(header(r,START_MS,null)));denies(()->decodeRows(header(r,PAUSED,"Y")));denies(()->decodeRows(header(r,QCOUNT,"99")));denies(()->decodeRows(participant(r,REV,"OLD")));denies(()->decodeRows(participant(r,TEAM,"OTHER")));denies(()->decodeRows(participant(r,SCOPE,"OTHER")));denies(()->decodeRows(participant(r,KEY,"OTHER")));denies(()->decodeRows(participant(r,SECONDS,"99")));denies(()->decodeRows(participant(r,POS,"1")));denies(()->decodeRows(new Rows(r.header(),r.participants(),r.questions(),rh.help())));denies(()->decodeRows(new Rows(rp.header(),r.participants(),rp.questions(),rp.help())));
        var reverse=new ArrayList<>(r.participants());Collections.reverse(reverse);yes(decodeRows(new Rows(r.header(),reverse,r.questions(),r.help())).equals(s));System.out.println("PASS: "+checks+" native field mapping checks (offline; no Helix calls)");}
}
